from typing import Any, ClassVar, Dict, List
from pathlib import Path

from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.shared.adapter.capability import CapabilityExecutor
from ontobdc.cli.component.widget.itree import InteractiveTreeWidget
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import InteractiveTreeCommandResponse
from ontobdc.container.plugin.capability.loader.container import (
    StorageContainerDataLoaderCapability,
)


class StorageContainerInteractiveInspectCommand(CliCommandPort):
    """
    Command for interactively inspecting a registered container.

    This command owns exactly one responsibility: rendering a container
    tree inside the interactive Textual collapsible tree viewer. It
    returns an InteractiveTreeCommandResponse so that the outer CLI
    shell skips markdown/static rendering (the command has already
    owned the terminal via the TUI).

    The static, pipe-friendly, rendering is the sole responsibility of
    StorageContainerInspectCommand so that each class keeps a single
    response contract and a single reason to change.
    """
    METADATA: CliCommandMetadata = CliCommandMetadata(
        id="ct_interactive_inspect",
        logical_component="container",
        description="Inspect a registered container in an interactive viewer.",
        arguments=[
            {
                "accepts": ["--container"],
                "optional": True,
                "valued": True,
                "parameter": "container",
                "description": (
                    "Select which container to inspect, by storage "
                    "identifier. When omitted, the container is resolved "
                    "from the current working directory."
                ),
                "type": "str",
            },
            {
                "accepts": ["--inspect"],
                "description": (
                    "Open the container's registered metadata along "
                    "with a tree summarizing its linkset and datasets "
                    "inside the interactive Textual viewer."
                ),
            },
            {
                "accepts": ["--interactive", "-i"],
                "valued": False,
                "description": (
                    "Open the container tree in the interactive Textual "
                    "viewer with keyboard/mouse collapse and expand, "
                    "search, keyboard navigation (e=expand all, c=collapse "
                    "all, q=quit, ↑/↓=navigate, Enter/Space=toggle)."
                ),
            },
        ],
    )

    def __init__(self, request: CliCommandRequest) -> None:
        self._request: CliCommandRequest = request

    INSPECT_FLAGS: ClassVar[List[str]] = ["--inspect"]
    CONTAINER_FLAG: ClassVar[str] = "--container"
    INTERACTIVE_FLAGS: ClassVar[List[str]] = ["--interactive", "-i"]

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """
        Match the interactive container inspection at the CLI routing stage.
        """
        if not args or args[0] != "container":
            return False

        return StorageContainerInteractiveInspectCommand._matches(args[1:])

    def check(self) -> bool:
        """
        Validate the scoped arguments and bind the selected container id.
        """
        if not self._matches(self._request.command_args):
            return False

        container_id: Any = self._request.context.get_parameter_value(
            "container_id"
        )
        return isinstance(container_id, str) and bool(container_id.strip())

    @staticmethod
    def _matches(scoped_args: List[str]) -> bool:
        """
        Report whether these scoped args are a --inspect request for the
        INTERACTIVE surface only.

        Mutually exclusive with StorageContainerInspectCommand: this
        matcher requires both --inspect and --interactive/-i to be present;
        the static matcher rejects inputs that carry --interactive/-i.
        Therefore exactly one of the two can match any given input.
        """
        if not any(flag in scoped_args for flag in StorageContainerInteractiveInspectCommand.INSPECT_FLAGS):
            return False

        if not any(flag in scoped_args for flag in StorageContainerInteractiveInspectCommand.INTERACTIVE_FLAGS):
            return False

        remaining: List[str] = list(scoped_args)
        for inspect_flag in StorageContainerInteractiveInspectCommand.INSPECT_FLAGS:
            if inspect_flag in remaining:
                remaining.remove(inspect_flag)
                break
        for interactive_flag in StorageContainerInteractiveInspectCommand.INTERACTIVE_FLAGS:
            if interactive_flag in remaining:
                remaining.remove(interactive_flag)
                break
        if not remaining:
            return True

        return (
            len(remaining) == 2
            and remaining[0] == StorageContainerInteractiveInspectCommand.CONTAINER_FLAG
            and bool(remaining[1].strip())
        )

    def run(self) -> InteractiveTreeCommandResponse:
        """
        Load the selected container data and render an interactive tree.
        """
        container_id_value: Any = self._request.context.get_parameter_value(
            "container_id"
        )
        if not isinstance(container_id_value, str):
            raise TypeError(
                "Container id must be a string, got "
                f"{type(container_id_value).__name__}."
            )

        container_id: str = container_id_value.strip()
        if not container_id:
            raise ValueError("Container id cannot be empty.")

        capability: StorageContainerDataLoaderCapability = (
            StorageContainerDataLoaderCapability(container_id)
        )
        container_data: Dict[str, Any] = CapabilityExecutor.execute(
            capability,
            self._request.context,
        )

        container_report: Dict[str, Any] = {
            "name": "container",
            "kind": "root",
            "children": [
                {
                    "name": "linkset",
                    "kind": "config",
                    "children": [],
                }
            ],
        }
        response_content: Dict[str, Any] = dict(container_data)
        response_content["tree"] = container_report

        widget = InteractiveTreeWidget()
        widget.title = "Container Inspection"
        widget.description = "Container data loaded successfully."
        widget.root = container_report

        container_path_value: Any = self._request.context.get_parameter_value(
            "container_path"
        )
        if isinstance(container_path_value, str) and container_path_value.strip():
            widget.content_root_path = Path(container_path_value)

        context_language: Any = getattr(self._request.context, "language", None)
        if isinstance(context_language, str) and context_language.strip():
            widget.language = context_language

        widget.context = self._request.context
        widget.show()

        return InteractiveTreeCommandResponse(
            title="Container Inspection",
            description="Container data loaded successfully.",
            content=response_content,
        )
