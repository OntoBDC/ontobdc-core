from typing import Any, Dict, List
from dataclasses import dataclass


@dataclass
class CliCommandMetadata:
    id: str
    logical_component: str
    description: str = ""
    usage: str = ""
    arguments: List[Dict[str, Any]] = None
    depends_on: List[str] | str = "DEFAULT"
    interactive: bool = False
    # Invocations ready to be copied, each with its `description` and its `command`.
    examples: List[Dict[str, str]] = None

    def __post_init__(self) -> None:
        if self.arguments is None:
            self.arguments = []

        if self.examples is None:
            self.examples = []

        if self.depends_on == "DEFAULT":
            self.depends_on = ["cli.is_root_dir_set"]
        elif self.depends_on is None:
            self.depends_on = []
