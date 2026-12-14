from pathlib import Path
from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.adapter.entity_facade_search import EntityFacadeSearch, LocatedFacade
from ontobdc.container.plugin.machine.entity_write.machine import EntityWriteRequest
from ontobdc.container.plugin.machine.entity_write.state import EntityWriteProcessState


class FacadeLocatedCapability(TransactionCapability):
    METADATA = CapabilityMetadata(
        id="org.ontobdc.container.plugin.capability.transformation.target.facade_located",
        version="1.0.0",
        name="Facade Located",
        description="Locate the facade of the entity, in the ontologies of BrasidataCenter or in the ones the datasets of the container and of the storage keep.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["storage", "facade", "entity", "write"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "The facade of the entity is located."},
            "debug_entry": {"en": "Looking for the facade of the entity."},
        },
    )

    def label(self, lang: str = "en") -> str:
        if lang.lower() == "pt-br":
            return "Facade localizada"
        return self.metadata.name

    def description(self, lang: str = "en") -> str:
        return self.metadata.description

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        """
        Leaves the facade in the context, where the states after this one read it. The ontologies BrasidataCenter
        ships are looked at first, and then the ones the datasets keep, the container's and the storage's; when none
        publishes a facade of the entity, the writing stops here.
        """
        container_path: Path = EntityWriteRequest.container_path(context)
        entity_iri: str = EntityWriteRequest.entity_iri(context)
        located: LocatedFacade = EntityFacadeSearch.locate(container_path, entity_iri, context.root_path)
        context.set_parameter_value(EntityWriteRequest.FACADE_KEY, located)

        return {
            "resulting_state": EntityWriteProcessState.FACADE_LOCATED,
            "entity_iri": entity_iri,
        }
