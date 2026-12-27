from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from rdflib import Graph

from ontobdc.container.adapter.dataset_ontology import DatasetOntologies
from ontobdc.container.adapter.entity_facade import EntityFacadeLocator
from ontobdc.container.domain.exception.entity import EntityFacadeNotFoundError
from ontobdc.container.domain.model.entity_facade import EntityFacade
from ontobdc.storage.adapter.file import StorageFileLocator
from ontobdc.storage.adapter.storage_addons import StorageAddons


@dataclass(frozen=True)
class LocatedFacade:
    """
    A facade and where it was found: ``ontology`` is the file of the ontology of a dataset or of an installed addon that
    publishes it, none when it is one of the ontologies BrasidataCenter ships.
    """

    facade: EntityFacade
    ontology: Optional[Path]


class EntityFacadeSearch:
    """
    Where the facade of an entity is looked for when only its IRI is known: in the ontologies BrasidataCenter ships,
    then in the ontologies the datasets keep in their own ``ontology/resource``, in the container and in every container
    the storage registers, and then in the ``ontology`` folder of each addon installed in the storage.
    """

    @classmethod
    def locate(cls, container_path: Path, entity_iri: str, root_path: str) -> LocatedFacade:
        """
        ``root_path`` is the root of the storage whose registered containers and installed addons are searched.

        Raises:
            EntityFacadeNotFoundError: no ontology of those places publishes a facade of ``entity_iri``.
        """
        try:
            return LocatedFacade(EntityFacadeLocator.of(entity_iri), None)
        except EntityFacadeNotFoundError:
            pass

        file: Path
        files = DatasetOntologies.files(DatasetOntologies.containers(container_path, root_path))
        for addon in StorageAddons.installed(Path(StorageFileLocator.resolve(root_path))):
            files.extend(sorted((addon / "ontology").rglob("*.ttl")))

        for file in files:
            graph: Graph = Graph()
            graph.parse(str(file), format="turtle")
            try:
                return LocatedFacade(EntityFacadeLocator.in_graph(graph, entity_iri), file)
            except EntityFacadeNotFoundError:
                continue

        raise EntityFacadeNotFoundError(
            f"No ontology of BrasidataCenter, of a dataset of the container or of the storage, or of an installed "
            f"addon publishes a facade of the entity <{entity_iri}>."
        )
