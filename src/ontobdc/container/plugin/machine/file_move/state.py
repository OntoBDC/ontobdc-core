from typing import Any, Dict

from ontobdc.container.plugin.machine.file_move.port import FileMoveProcessStatePort


class FileMoveProcessState(FileMoveProcessStatePort):
    """
    The states the move of a file or folder of a container passes through.

    A move that may not happen, or that fails, is not a state: it is an exception, and ends the command.
    """

    UNDEFINED = "__undefined__"
    MOVE_VALIDATED = "__move_validated__"
    FILE_MOVED = "__file_moved__"
    FILE_HISTORY_RELOCATED = "__file_history_relocated__"
    DOCUMENT_REFERENCES_REPOINTED = "__document_references_repointed__"
    MOVED_CONTAINER_REFRESHED = "__moved_container_refreshed__"

    def __init__(self, _: str) -> None:
        self._labels: Dict[str, str] = {}
        self._descriptions: Dict[str, str] = {}

    def bind_presentation_metadata(self, label: Any = None, description: Any = None) -> None:
        self._labels = self._normalize_presentation_metadata(label)
        self._descriptions = self._normalize_presentation_metadata(description)

    def label(self, lang: str = "en") -> str:
        return self._localized_presentation_metadata(self._labels, lang, self.value)

    def description(self, lang: str = "en") -> str:
        return self._localized_presentation_metadata(self._descriptions, lang, "")

    @staticmethod
    def get_state(state: str) -> "FileMoveProcessState":
        return getattr(FileMoveProcessState, state.upper())

    @staticmethod
    def _normalize_presentation_metadata(value: Any) -> Dict[str, str]:
        if isinstance(value, str):
            return {"en": value}
        if not isinstance(value, dict):
            return {}

        return {
            str(language).strip().lower().replace("_", "-"): str(text)
            for language, text in value.items()
            if str(language).strip() and text is not None
        }

    @staticmethod
    def _localized_presentation_metadata(values: Dict[str, str], lang: str, default: str) -> str:
        normalized_lang: str = lang.strip().lower().replace("_", "-")
        return values.get(normalized_lang, values.get("en", default))
