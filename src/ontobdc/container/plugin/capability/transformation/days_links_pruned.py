from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.plugin.machine.container_refresh.state import ContainerRefreshProcessState
from ontobdc.context.plugin.capability.transformation.days_cataloged import DaysCatalogedCapability


class ContainerDaysLinksPrunedCapability(DaysCatalogedCapability):
    """Reuse the pruning of the days as a state of the container refresh."""

    METADATA = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "days_links_pruned"
        ),
        version="1.0.0",
        name="Days Links Pruned",
        description=(
            "Take from each day the related documents that are no longer active in the container: "
            "the files the RO-Crate does not record any more, because they were moved, renamed or deleted."
        ),
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["storage", "container", "refresh", "calendar", "day", "entity", "write"],
        supported_languages=["en", "pt-br"],
        input_schema={"properties": {}},
        output_schema={"properties": {}},
        log_message={
            "info": {"en": "The documents that are no longer active were taken from the days."},
            "debug_entry": {"en": "Taking the documents that are no longer active from the days."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return ContainerRefreshProcessState.DAYS_LINKS_PRUNED.label(lang)

    def description(self, lang: str = "en") -> str:
        return ContainerRefreshProcessState.DAYS_LINKS_PRUNED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        return {
            "resulting_state": ContainerRefreshProcessState.DAYS_LINKS_PRUNED,
            "pruned": self.prune(context),
        }
