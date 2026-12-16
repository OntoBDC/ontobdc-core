from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.adapter.file_move import FileMoveRequest
from ontobdc.container.plugin.machine.file_move.state import FileMoveProcessState


class FileMovedCapability(TransactionCapability):
    """
    Moves the file or folder, which has to be validated again: the disk is the one that says whether the move may happen.
    """

    METADATA: CapabilityMetadata = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "file_moved"
        ),
        version="1.0.0",
        name="File Moved",
        description="Move the file or folder into the folder, keeping its name.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "move"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "File Moved."},
            "debug_entry": {"en": "Reaching the state File Moved."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return FileMoveProcessState.FILE_MOVED.label(lang)

    def description(self, lang: str = "en") -> str:
        return FileMoveProcessState.FILE_MOVED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        source, destination = FileMoveRequest.validate(context)
        source.rename(destination)

        return {
            "resulting_state": FileMoveProcessState.FILE_MOVED,
            "from": FileMoveRequest.relative(context, source),
            "to": FileMoveRequest.relative(context, destination),
        }
