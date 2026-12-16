from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.adapter.file_move import FileMoveRequest
from ontobdc.container.plugin.machine.file_move.state import FileMoveProcessState
from ontobdc.storage.plugin.machine.file_reconciliation.machine import FileReconciliationStateTransitionHandler


class FileHistoryRelocatedCapability(TransactionCapability):
    """
    Runs the reconciliation of the files of the container: what moved is the file that held its content, wherever it is, so
    the history it had goes on with it.
    """

    METADATA: CapabilityMetadata = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "file_history_relocated"
        ),
        version="1.0.0",
        name="File History Relocated",
        description="Record in the history the RO-Crate keeps of the files where the moved files are now, finding them again by the hash of their content.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "move"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "File History Relocated."},
            "debug_entry": {"en": "Reaching the state File History Relocated."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return FileMoveProcessState.FILE_HISTORY_RELOCATED.label(lang)

    def description(self, lang: str = "en") -> str:
        return FileMoveProcessState.FILE_HISTORY_RELOCATED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        result: Dict[str, Any] = FileReconciliationStateTransitionHandler(context).execute()

        return {
            "resulting_state": FileMoveProcessState.FILE_HISTORY_RELOCATED,
            "relocated": result["relocated"],
            "ambiguous": result["ambiguous"],
        }
