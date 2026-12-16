from pathlib import Path
from typing import List, Optional

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from ontobdc.shared.domain.vocabulary import CT, OBDC
from ontobdc.storage.adapter.bootstrap import StorageBootstrap
from ontobdc.storage.adapter.identifier import ContainerIdentifier


def _resolve_container_path(container_path: Optional[str]) -> Optional[Path]:
    if not isinstance(container_path, str) or not container_path.strip():
        return None

    return Path(container_path).expanduser().resolve()


def _resolve_root_path(root_path: Optional[str]) -> Optional[Path]:
    if not isinstance(root_path, str) or not root_path.strip():
        return None

    return Path(root_path).expanduser().resolve()


def _is_contained(container_path: Path, root_path: Path) -> bool:
    try:
        container_path.relative_to(root_path)
        return True
    except ValueError:
        return False


def _load_container_graph(container_storage_file_path: Path) -> Optional[Graph]:
    container_graph: Graph = Graph()
    try:
        container_graph.parse(str(container_storage_file_path), format="turtle")
    except Exception:
        return None

    return container_graph


def _resolve_container_subject(container_graph: Graph) -> Optional[URIRef]:
    container_subjects: List[URIRef] = [
        subject
        for subject in container_graph.subjects(RDF.type, OBDC.DataContainer)
        if isinstance(subject, URIRef)
    ]
    if len(container_subjects) != 1:
        return None

    return container_subjects[0]


def _has_required_value(container_graph: Graph, subject: URIRef, predicate: URIRef) -> bool:
    values: List[str] = [
        str(obj).strip()
        for obj in container_graph.objects(subject, predicate)
        if str(obj).strip()
    ]
    return len(values) > 0


def _has_single_literal(container_graph: Graph, subject: URIRef, predicate: URIRef) -> bool:
    """A value the container must state once, which can be empty: a container may have no description."""
    values: List[object] = list(container_graph.objects(subject, predicate))
    return len(values) == 1 and isinstance(values[0], Literal)


def _states_no_location(container_graph: Graph) -> bool:
    """
    The container metadata does not say where the container is, nor where its datasets are on a disk: it lives
    inside the container, which can be moved or copied. A dataset is stated by where it is in the container,
    relative to it; where the container is on a disk is the storage index's alone.
    """
    return not any(container_graph.triples((None, PROV.atLocation, None)))


def _has_valid_identifier(
    container_graph: Graph,
    subject: URIRef,
) -> bool:
    identifier_values: List[str] = [
        str(identifier).strip()
        for identifier in container_graph.objects(subject, DCTERMS.identifier)
        if str(identifier).strip()
    ]
    if identifier_values != [str(subject)]:
        return False

    return ContainerIdentifier.is_valid(identifier_values[0])


def main(
    container_path: Optional[str] = None,
    root_path: Optional[str] = None,
) -> int:
    resolved_container_path: Optional[Path] = _resolve_container_path(container_path)
    resolved_root_path: Optional[Path] = _resolve_root_path(root_path)
    if resolved_container_path is None or resolved_root_path is None:
        return 1

    if not resolved_container_path.is_dir():
        return 1

    if not _is_contained(resolved_container_path, resolved_root_path):
        return 1

    container_storage_file_path: Path = StorageBootstrap.get_container_storage_file_path(
        resolved_container_path,
    )
    if not container_storage_file_path.is_file():
        return 1

    container_graph: Optional[Graph] = _load_container_graph(container_storage_file_path)
    if container_graph is None:
        return 1

    container_subject: Optional[URIRef] = _resolve_container_subject(container_graph)
    if container_subject is None:
        return 1

    if not _has_valid_identifier(container_graph, container_subject):
        return 1

    if not _has_required_value(container_graph, container_subject, DCTERMS.title):
        return 1

    if not _has_single_literal(container_graph, container_subject, CT.description):
        return 1

    if not _has_required_value(container_graph, container_subject, CT.creationDate):
        return 1

    if not _states_no_location(container_graph):
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
