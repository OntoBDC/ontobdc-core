from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.container.adapter.document_references import DocumentReferences
from ontobdc.container.adapter.file_move import FileMoveRequest
from ontobdc.container.plugin.machine.file_move.state import FileMoveProcessState
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata


class DocumentReferencesRepointedCapability(TransactionCapability):
    """
    Makes what the datasets of the container say of the documents of the moved file, or of the files of the moved folder,
    refer to the documents they are now: a document is named by its path.
    """

    METADATA: CapabilityMetadata = CapabilityMetadata(
        id=(
            "org.ontobdc.container.plugin.capability.transformation.target."
            "document_references_repointed"
        ),
        version="1.0.0",
        name="Document References Repointed",
        description="Make the references the datasets keep to the documents of the moved files refer to the documents they are now.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "move", "dataset"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "Document References Repointed."},
            "debug_entry": {"en": "Reaching the state Document References Repointed."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return FileMoveProcessState.DOCUMENT_REFERENCES_REPOINTED.label(lang)

    def description(self, lang: str = "en") -> str:
        return FileMoveProcessState.DOCUMENT_REFERENCES_REPOINTED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        source, destination = FileMoveRequest.paths(context)
        changed: Dict[str, int] = DocumentReferences.repoint(
            FileMoveRequest.container(context),
            FileMoveRequest.relative(context, source),
            FileMoveRequest.relative(context, destination),
        )

        return {
            "resulting_state": FileMoveProcessState.DOCUMENT_REFERENCES_REPOINTED,
            "references": changed,
        }
