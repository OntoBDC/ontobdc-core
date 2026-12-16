from pathlib import Path
from typing import Any, ClassVar, Dict, List

import yaml

from ontobdc.shared.adapter.statechart import StatechartLocator
from ontobdc.shared.adapter.worker import StateWorkerAdapter
from ontobdc.container.plugin.machine.file_move.port import FileMoveProcessStatePort


class FileMoveStatechart:
    """
    Provide the statechart definition independently of machine execution.

    A system that has more to do when a file moves (the references to its path are in more places) subclasses it, with
    its own statechart file and the capability that each state of it runs.
    """

    PACKAGE: ClassVar[str] = "ontobdc.container.plugin.machine.file_move"
    FILE: ClassVar[str] = "standard_file_move.yaml"
    STATE_CONTEXT_NAME: ClassVar[str] = "FileMoveProcessStatePort"

    CAPABILITY_IDS: ClassVar[Dict[str, str]] = {
        "move_validated": (
            "org.ontobdc.container.plugin.capability.transformation.target.move_validated"
        ),
        "file_moved": (
            "org.ontobdc.container.plugin.capability.transformation.target.file_moved"
        ),
        "file_history_relocated": (
            "org.ontobdc.container.plugin.capability.transformation.target.file_history_relocated"
        ),
        "document_references_repointed": (
            "org.ontobdc.container.plugin.capability.transformation.target.document_references_repointed"
        ),
        "moved_container_refreshed": (
            "org.ontobdc.container.plugin.capability.transformation.target.moved_container_refreshed"
        ),
    }

    @classmethod
    def path(cls) -> Path:
        return StatechartLocator.locate(cls.PACKAGE, cls.FILE)

    @classmethod
    def sequence(cls) -> List[str]:
        data: Any = yaml.safe_load(cls.path().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError("File move statechart must be a mapping.")

        return StateWorkerAdapter.compute_state_sequence(data)

    @classmethod
    def capability_id(cls, state: FileMoveProcessStatePort) -> str:
        state_name: str = state.value.strip("_")
        capability_id: str = cls.CAPABILITY_IDS.get(state_name)
        if capability_id is None:
            raise ValueError(f"File move capability identifier not declared for state: {state.value}")

        return capability_id
