from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from rdflib import Graph

from ontobdc.container.adapter.dataset_ontology import DatasetOntologies
from ontobdc.container.adapter.entity_facade import EntityFacadeLocator
from ontobdc.container.domain.exception.entity import EntityFacadeNotFoundError
from ontobdc.container.domain.model.entity_facade import EntityFacade


@dataclass(frozen=True)
class LocatedFacade:
    """
    A facade and where it was found: ``ontology`` is the file of the ontology a dataset keeps that publishes it, none
    when it is one of the ontologies BrasidataCenter ships.
    """

    facade: EntityFacade
    ontology: Optional[Path]


class EntityFacadeSearch:
    """
    Where the facade of an entity is looked for when only its IRI is known: in the ontologies BrasidataCenter ships, and
    then in the ontologies the datasets keep in their own ``ontology/resource`` (where an addon puts the ontology of the
    entity it makes), in the container and in every container the storage registers.
    """

    @classmethod
    def locate(cls, container_path: Path, entity_iri: str, root_path: str) -> LocatedFacade:
        """
        ``root_path`` is the root of the storage whose registered containers are searched.

        Raises:
            EntityFacadeNotFoundError: no ontology of those places publishes a facade of ``entity_iri``.
        """
        try:
            return LocatedFacade(EntityFacadeLocator.of(entity_iri), None)
        except EntityFacadeNotFoundError:
            pass

        file: Path
        for file in DatasetOntologies.files(DatasetOntologies.containers(container_path, root_path)):
            graph: Graph = Graph()
            graph.parse(str(file), format="turtle")
            try:
                return LocatedFacade(EntityFacadeLocator.in_graph(graph, entity_iri), file)
            except EntityFacadeNotFoundError:
                continue

        raise EntityFacadeNotFoundError(
            f"No ontology of BrasidataCenter, nor one kept by a dataset of the container or of the storage, "
            f"publishes a facade of the entity <{entity_iri}>."
        )
