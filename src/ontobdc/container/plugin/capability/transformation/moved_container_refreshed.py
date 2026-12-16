from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.adapter.file_move import FileMoveRequest
from ontobdc.container.plugin.machine.file_move.state import FileMoveProcessState
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.container.plugin.machine.container_refresh.machine import ContainerRefreshStateTransitionHandler


class MovedContainerRefreshedCapability(TransactionCapability):
    """
    Refreshes the container the way the command that refreshes it does, so its Data Package, RO-Crate and days say the
    files where they are now.
    """

    METADATA: CapabilityMetadata = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "moved_container_refreshed"
        ),
        version="1.0.0",
        name="Moved Container Refreshed",
        description="Refresh the container from the files it holds now.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "move"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "Moved Container Refreshed."},
            "debug_entry": {"en": "Reaching the state Moved Container Refreshed."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return FileMoveProcessState.MOVED_CONTAINER_REFRESHED.label(lang)

    def description(self, lang: str = "en") -> str:
        return FileMoveProcessState.MOVED_CONTAINER_REFRESHED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        response: CommandResponse = ContainerRefreshStateTransitionHandler(context=context).execute()

        return {
            "resulting_state": FileMoveProcessState.MOVED_CONTAINER_REFRESHED,
            **(response.content or {}),
        }
