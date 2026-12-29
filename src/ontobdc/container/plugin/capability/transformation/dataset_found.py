import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.adapter.parameter import RequiredParameter
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.plugin.machine.entity_write.machine import EntityWriteRequest
from ontobdc.container.plugin.machine.entity_write.state import EntityWriteProcessState
from ontobdc.shared.adapter.slug import TitleSlug
from ontobdc.container.adapter.entity_facade import EntityFacadeLocator
from ontobdc.container.domain.model.entity_facade import EntityFacade
from ontobdc.container.plugin.check.is_dataset_structure_valid.hotfix import (
    main as make_dataset_structure,
)
from ontobdc.container.plugin.machine.dataset_create.machine import (
    DatasetCreateStateTransitionHandler,
)


class DatasetFoundCapability(TransactionCapability):
    DATASET_CREATE_TITLE_KEY: str = "dataset_title"

    METADATA = CapabilityMetadata(
        id="org.ontobdc.container.plugin.capability.transformation.target.dataset_found",
        version="1.0.0",
        name="Dataset Found",
        description="Find the container dataset that holds the entity or, when it has none, create it.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["storage", "dataset", "entity", "write"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "The container has a dataset that holds the entity."},
            "debug_entry": {"en": "Looking for the container dataset that holds the entity."},
        },
    )

    def label(self, lang: str = "en") -> str:
        if lang.lower() == "pt-br":
            return "Dataset encontrado"
        return self.metadata.name

    def description(self, lang: str = "en") -> str:
        return self.metadata.description

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        """
        The first dataset of the container that holds the entity is the one
        used. When there is none, one is created for the entity, titled with
        the title the caller asked for when it did, else named after its facade.
        """
        container_path: Path = EntityWriteRequest.container_path(context)
        entity_iri: str = EntityWriteRequest.entity_iri(context)
        facade: EntityFacade = EntityWriteRequest.facade(context)

        dataset_title: str = RequiredParameter.optional(context, EntityWriteRequest.DATASET_TITLE_KEY) or facade.name
        dataset_path: Path = container_path / TitleSlug.of(dataset_title)
        if dataset_path.exists():
            raise FileExistsError(
                f"{dataset_path} exists but is not a dataset that holds <{entity_iri}>."
            )

        context.set_parameter_value(EntityWriteRequest.DATASET_PATH_KEY, str(dataset_path))
        # The creation of a dataset reads its title from here, and what the caller had here is given back.
        title_given: bool = context.has_parameter(self.DATASET_CREATE_TITLE_KEY)
        previous_title: Any = context.get_parameter_value(self.DATASET_CREATE_TITLE_KEY) if title_given else None
        context.set_parameter_value(self.DATASET_CREATE_TITLE_KEY, dataset_title)
        try:
            DatasetCreateStateTransitionHandler(context).execute()
        finally:
            context.delete_parameter(self.DATASET_CREATE_TITLE_KEY)
            if title_given:
                context.set_parameter_value(self.DATASET_CREATE_TITLE_KEY, previous_title)
        if make_dataset_structure(dataset_path=str(dataset_path)) != 0:
            raise RuntimeError(
                f"Failed to make the structure of the dataset at {dataset_path}."
            )

        # An entity of an addon is described by the ontology its dataset keeps: the dataset made for it keeps the one
        # that published its facade.
        ontology: Optional[Path] = EntityWriteRequest.ontology_file(context)
        if ontology is not None:
            resource: Path = dataset_path / EntityFacadeLocator.DATASET_ONTOLOGY
            resource.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ontology, resource / ontology.name)

        return {
            "resulting_state": EntityWriteProcessState.DATASET_FOUND,
            "dataset_path": str(dataset_path),
            "created": True,
        }
