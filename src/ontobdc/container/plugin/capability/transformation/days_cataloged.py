from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.plugin.machine.container_refresh.state import ContainerRefreshProcessState
from ontobdc.context.plugin.capability.transformation.days_cataloged import DaysCatalogedCapability


class ContainerDaysCatalogedCapability(DaysCatalogedCapability):
    """Reuse the cataloging of the days of the dates of the files as a state of the container refresh."""

    METADATA = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "days_cataloged"
        ),
        version="1.0.0",
        name="Days Cataloged",
        description=(
            "Create the day of each date of the timestamps the RO-Crate records for the files, "
            "and relate each file to the day of its date, by reusing the capability of the context."
        ),
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["storage", "container", "refresh", "calendar", "day", "entity", "write"],
        supported_languages=["en", "pt-br"],
        input_schema={"properties": {}},
        output_schema={"properties": {}},
        log_message={
            "info": {"en": "The days of the dates of the files were cataloged."},
            "debug_entry": {"en": "Cataloging the days of the dates of the files."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return ContainerRefreshProcessState.DAYS_CATALOGED.label(lang)

    def description(self, lang: str = "en") -> str:
        return ContainerRefreshProcessState.DAYS_CATALOGED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        result: Dict[str, Any] = super().execute(context)
        result["resulting_state"] = ContainerRefreshProcessState.DAYS_CATALOGED

        return result
