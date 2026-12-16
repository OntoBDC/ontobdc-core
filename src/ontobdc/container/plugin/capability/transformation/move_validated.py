from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.adapter.file_move import FileMoveRequest
from ontobdc.container.plugin.machine.file_move.state import FileMoveProcessState


class MoveValidatedCapability(TransactionCapability):
    """
    Refuses the move that may not happen, with the reason, before anything is touched.
    """

    METADATA: CapabilityMetadata = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "move_validated"
        ),
        version="1.0.0",
        name="Move Validated",
        description="Check that the file or folder may be moved into the folder: it exists, the folder is one of the container, nothing of the same name is there, and neither is in a dataset.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "move"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "Move Validated."},
            "debug_entry": {"en": "Reaching the state Move Validated."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return FileMoveProcessState.MOVE_VALIDATED.label(lang)

    def description(self, lang: str = "en") -> str:
        return FileMoveProcessState.MOVE_VALIDATED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        FileMoveRequest.validate(context)

        return {"resulting_state": FileMoveProcessState.MOVE_VALIDATED}
