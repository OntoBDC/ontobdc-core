from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.context.plugin.capability.transformation.days_cataloged import DaysCatalogedCapability
from ontobdc.context.plugin.machine.action_dates_catalog.state import ActionDatesCatalogProcessState


class DaysLinksPrunedCapability(DaysCatalogedCapability):
    """
    Takes from each day the related documents that are no longer active: the files the RO-Crate does not record as
    files of the container any more, because they were moved, renamed or deleted. The day stays.
    """

    METADATA = CapabilityMetadata(
        id=(
            "org.ontobdc.context.plugin.capability.transformation.target."
            "days_links_pruned"
        ),
        version="1.0.0",
        name="Days Links Pruned",
        description=(
            "Take from each day the related documents that are no longer active in the container: "
            "the files the RO-Crate does not record any more, because they were moved, renamed or deleted."
        ),
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "calendar", "day", "entity", "write"],
        supported_languages=["en", "pt-br"],
        input_schema={"properties": {}},
        output_schema={"properties": {}},
        log_message={
            "info": {"en": "The documents that are no longer active were taken from the days."},
            "debug_entry": {"en": "Taking the documents that are no longer active from the days."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return ActionDatesCatalogProcessState.DAYS_LINKS_PRUNED.label(lang)

    def description(self, lang: str = "en") -> str:
        return ActionDatesCatalogProcessState.DAYS_LINKS_PRUNED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        return {
            "resulting_state": ActionDatesCatalogProcessState.DAYS_LINKS_PRUNED,
            "pruned": self.prune(context),
        }
