from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from ontobdc.shared.domain.vocabulary import CT, OBDC
from ontobdc.storage.adapter.bootstrap import StorageBootstrap
from ontobdc.storage.adapter.identifier import ContainerIdentifier


GENERATED_DESCRIPTION_PREFIX: str = "Local storage container at "


def _resolve_path(path_value: Optional[str]) -> Optional[Path]:
    if not isinstance(path_value, str) or not path_value.strip():
        return None

    return Path(path_value).expanduser().resolve()


def _is_contained(container_path: Path, root_path: Path) -> bool:
    try:
        container_path.relative_to(root_path)
        return True
    except ValueError:
        return False


def _existing_container_id(
    container_storage_file_path: Path,
) -> Optional[str]:
    """The container's existing, already-valid identifier, if any.

    Identity is minted once and kept for the container's lifetime — this
    never recomputes an id from the path, it only recovers one already on
    disk so a healthy container is left untouched.
    """
    existing = _load_existing_container_graph(container_storage_file_path)
    if existing is None:
        return None

    container_graph, container_subject = existing
    identifier: Optional[object] = container_graph.value(
        container_subject, DCTERMS.identifier
    )
    if identifier is None:
        return None

    candidate: str = str(identifier).strip()
    if candidate and ContainerIdentifier.is_valid(candidate):
        return candidate

    return None


def _build_container_title(
    container_path: Path,
    requested_title: Optional[str],
) -> str:
    if requested_title is not None:
        normalized_title: str = requested_title.strip()
        if not normalized_title:
            raise ValueError("Container title cannot be empty.")

        return normalized_title

    container_name: str = container_path.name.strip()
    if container_name:
        return f"Storage Container: {container_name}"

    return "Storage Container"


def _bind_namespaces(container_graph: Graph) -> None:
    container_graph.bind("dcterms", DCTERMS)
    container_graph.bind("ct", CT)
    container_graph.bind("prov", PROV)
    container_graph.bind("xsd", XSD)
    container_graph.bind("obdc", OBDC)


def _load_existing_container_graph(
    container_storage_file_path: Path,
) -> Optional[Tuple[Graph, URIRef]]:
    if not container_storage_file_path.is_file():
        return None

    container_graph: Graph = Graph()
    try:
        container_graph.parse(
            str(container_storage_file_path),
            format="turtle",
        )
    except Exception:
        return None

    container_subjects = [
        subject
        for subject in container_graph.subjects(
            RDF.type,
            OBDC.DataContainer,
        )
        if isinstance(subject, URIRef)
    ]
    if len(container_subjects) != 1:
        return None

    return container_graph, container_subjects[0]


def _rewrite_container_subject(
    source_graph: Graph,
    source_subject: URIRef,
    target_subject: URIRef,
) -> Graph:
    rewritten_graph: Graph = Graph()
    for prefix, namespace in source_graph.namespaces():
        rewritten_graph.bind(prefix, namespace)
    _bind_namespaces(rewritten_graph)

    for subject, predicate, object_value in source_graph:
        rewritten_graph.add(
            (
                target_subject if subject == source_subject else subject,
                predicate,
                target_subject if object_value == source_subject else object_value,
            )
        )

    return rewritten_graph


def _ensure_semantic_metadata(
    container_graph: Graph,
    container_ref: URIRef,
    container_path: Path,
    requested_title: Optional[str],
) -> None:
    container_title: str = _build_container_title(
        container_path,
        requested_title,
    )
    if requested_title is not None:
        container_graph.remove((container_ref, DCTERMS.title, None))
        container_graph.remove((container_ref, CT.description, None))

    if len(list(container_graph.objects(container_ref, DCTERMS.title))) == 0:
        container_graph.add(
            (
                container_ref,
                DCTERMS.title,
                Literal(container_title, lang="en"),
            )
        )

    descriptions: List[object] = list(container_graph.objects(container_ref, CT.description))
    if len(descriptions) > 1:
        # An empty description used to be taken for a missing one, and the one made here was added beside it.
        # The container states one description: the one it was given, not the one made here.
        for description in descriptions:
            if str(description).startswith(GENERATED_DESCRIPTION_PREFIX):
                container_graph.remove((container_ref, CT.description, description))

    if len(list(container_graph.objects(container_ref, CT.description))) == 0:
        container_graph.add(
            (
                container_ref,
                CT.description,
                Literal(
                    f"{GENERATED_DESCRIPTION_PREFIX}{container_title}",
                    lang="en",
                ),
            )
        )

    if len(list(container_graph.objects(container_ref, CT.creationDate))) == 0:
        container_graph.add(
            (
                container_ref,
                CT.creationDate,
                Literal(
                    datetime.now(timezone.utc).isoformat(),
                    datatype=XSD.dateTime,
                ),
            )
        )


def _relative_location(location: str, container_path: Path) -> Optional[str]:
    """
    Where a dataset an older version registered is in the container, relative to it: the location it stated, when
    that is inside the container, else the directory of the container that is called as the one it stated (the
    location is the one of another computer, or of the container before it was moved). None when there is none.
    """
    parsed = urlparse(location.strip())
    stated: Path = Path(url2pathname(unquote(parsed.path if parsed.scheme else location.strip())))
    try:
        return stated.relative_to(container_path).as_posix()
    except ValueError:
        pass
    name: str = stated.name
    return name if name and (container_path / name).is_dir() else None


def _migrate_legacy_datasets(graph: Graph, container_ref: URIRef, container_path: Path) -> None:
    """
    Brings the datasets an older version registered in the container metadata to the form it has now: each is
    stated by where it is in the container, relative to it, and no location of a computer is left. An entry
    for a dataset another entry states already (the registration was made again), or for one that is not in the
    container any more, is taken out.
    """
    stated: dict = {str(path): subject for subject, path in graph.subject_objects(OBDC.relativeLocation)}
    for subject, location in list(graph.subject_objects(PROV.atLocation)):
        graph.remove((subject, PROV.atLocation, location))
        if subject == container_ref or (subject, RDF.type, OBDC.EntityDataset) not in graph:
            continue
        if (subject, OBDC.relativeLocation, None) in graph:
            continue
        relative: Optional[str] = _relative_location(str(location), container_path)
        if relative is None or relative in stated:
            for predicate, obj in list(graph.predicate_objects(subject)):
                graph.remove((subject, predicate, obj))
            for owner, predicate in list(graph.subject_predicates(subject)):
                graph.remove((owner, predicate, subject))
            continue
        graph.add((subject, OBDC.relativeLocation, Literal(relative)))
        stated[relative] = subject
        for description in list(graph.objects(subject, DCTERMS.description)):
            graph.remove((subject, DCTERMS.description, description))
        graph.add((subject, DCTERMS.description, Literal(f"Storage dataset {Path(relative).name}")))


def _build_container_graph(
    container_id: str,
    container_path: Path,
    container_storage_file_path: Path,
    requested_title: Optional[str],
) -> Graph:
    container_ref: URIRef = URIRef(container_id)
    existing = _load_existing_container_graph(container_storage_file_path)

    if existing is None:
        container_graph: Graph = Graph()
        _bind_namespaces(container_graph)
    else:
        source_graph, source_subject = existing
        container_graph = _rewrite_container_subject(
            source_graph,
            source_subject,
            container_ref,
        )

    container_graph.add((container_ref, RDF.type, OBDC.DataContainer))
    container_graph.remove((container_ref, DCTERMS.identifier, None))
    container_graph.add(
        (container_ref, DCTERMS.identifier, Literal(container_id))
    )
    # The metadata of a container does not say where the container is: it is inside it. The location is
    # the storage index's. A location an older version wrote is taken out, with the ones of its datasets.
    _migrate_legacy_datasets(container_graph, container_ref, container_path)
    _ensure_semantic_metadata(
        container_graph,
        container_ref,
        container_path,
        requested_title,
    )
    return container_graph


def main(
    container_path: Optional[str] = None,
    root_path: Optional[str] = None,
    container_title: Optional[str] = None,
) -> int:
    resolved_container_path: Optional[Path] = _resolve_path(container_path)
    resolved_root_path: Optional[Path] = _resolve_path(root_path)
    if resolved_container_path is None or resolved_root_path is None:
        return 1

    if not _is_contained(resolved_container_path, resolved_root_path):
        return 1

    try:
        resolved_container_path.mkdir(parents=True, exist_ok=True)
        StorageBootstrap.ensure_ontobdc_directory(resolved_container_path)

        container_storage_file_path: Path = StorageBootstrap.get_container_storage_file_path(
            resolved_container_path
        )
        container_id: str = (
            _existing_container_id(container_storage_file_path)
            or ContainerIdentifier.generate()
        )
        container_graph: Graph = _build_container_graph(
            container_id,
            resolved_container_path,
            container_storage_file_path,
            container_title,
        )
        serialized_graph: bytes = container_graph.serialize(
            format="turtle",
            encoding="utf-8",
        )
        container_storage_file_path.write_bytes(serialized_graph)
        return 0
    except Exception:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
