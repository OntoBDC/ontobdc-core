from typing import Any, ClassVar, Dict, List
from pathlib import Path

import yaml

from ontobdc.shared.adapter.statechart import StatechartLocator
from ontobdc.shared.adapter.worker import StateWorkerAdapter
from ontobdc.context.plugin.machine.alternative_files_catalog.port import AlternativeFilesCatalogProcessStatePort


class AlternativeFilesCatalogStatechart:
    """Provide the statechart definition independently of machine execution."""

    PACKAGE: str = "ontobdc.context.plugin.machine.alternative_files_catalog"
    FILE: str = "standard_alternative_files_catalog.yaml"

    CAPABILITY_IDS: ClassVar[Dict[str, str]] = {
        "heic_png_converted": (
            "org.ontobdc.context.plugin.capability.transformation.target."
            "heic_png_converted"
        ),
        "heic_thumbnail_converted": (
            "org.ontobdc.context.plugin.capability.transformation.target."
            "heic_thumbnail_converted"
        ),
    }

    @classmethod
    def path(cls) -> Path:
        return StatechartLocator.locate(cls.PACKAGE, cls.FILE)

    @classmethod
    def sequence(cls) -> List[str]:
        data: Any = yaml.safe_load(cls.path().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError("Alternative files catalog statechart must be a mapping.")

        return StateWorkerAdapter.compute_state_sequence(data)

    @classmethod
    def capability_id(cls, state: AlternativeFilesCatalogProcessStatePort) -> str:
        state_name: str = state.value.strip("_")
        capability_id: str = cls.CAPABILITY_IDS.get(state_name)
        if capability_id is None:
            raise ValueError(
                f"Alternative files catalog capability identifier not declared for state: {state.value}"
            )
        return capability_id

    @classmethod
    def is_terminal(cls, state: AlternativeFilesCatalogProcessStatePort) -> bool:
        return state.value.strip("_") == cls.sequence()[-1]
