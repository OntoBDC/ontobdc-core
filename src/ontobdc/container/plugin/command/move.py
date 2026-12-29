from typing import Any, ClassVar, Dict, List, Optional

from ontobdc.cli.adapter.logger import NullLogRepository
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.cli.domain.model.logger import LogStrategyConfig
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.port.logger import LoggerAwarePort, LogRepositoryPort
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.container.plugin.machine.file_move.machine import FileMoveStateTransitionHandler


class ContainerMoveCommand(CliCommandPort, LoggerAwarePort):
    """
    Command for moving a file or folder of a container into another folder of it.

    The move runs the file move machine: it is validated, done on disk, the history the RO-Crate keeps of the files is
    brought along and the container is refreshed. What is moved keeps its name. Nothing is moved out of a dataset, into
    one, or with one, and nothing of the hidden folders the container keeps for itself.
    """

    METADATA: CliCommandMetadata = CliCommandMetadata(
        id="ct_move",
        logical_component="container",
        description="Move a file or folder of a container into another folder of it.",
        arguments=[
            {
                "accepts": ["--move"],
                "valued": True,
                "parameter": "file_move_source",
                "description": "Path, relative to the container, of the file or folder to move.",
                "type": "str",
                "usage": "ontobdc container --move <path> --to <folder> [--container <id-or-path>]",
            },
            {
                "accepts": ["--to"],
                "valued": True,
                "parameter": "file_move_target",
                "description": "Path, relative to the container, of the folder it is moved into; `.` is the container itself.",
                "type": "str",
            },
            {
                "accepts": ["--container"],
                "optional": True,
                "valued": True,
                "parameter": "container",
                "description": (
                    "Select the container, by storage identifier or filesystem path. When omitted, it is resolved "
                    "from the current working directory."
                ),
                "type": "str",
            },
        ],
    )

    COMPONENT: ClassVar[str] = "container"
    MOVE_FLAG: ClassVar[str] = "--move"
    TO_FLAG: ClassVar[str] = "--to"
    CONTAINER_FLAG: ClassVar[str] = "--container"
    SOURCE_KEY: ClassVar[str] = "file_move_source"
    TARGET_KEY: ClassVar[str] = "file_move_target"

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """
        Match the container move command at the CLI routing stage.
        """
        if not args or args[0] != ContainerMoveCommand.COMPONENT:
            return False

        return ContainerMoveCommand.values(args[1:]) is not None

    @classmethod
    def values(cls, scoped_args: List[str]) -> Optional[Dict[str, str]]:
        """
        The value of each flag when these scoped args are --move and --to with a value each and optionally --container
        with one, in any order; none when they are anything else.
        """
        found: Dict[str, str] = {}
        remaining: List[str] = list(scoped_args)
        while remaining:
            flag: str = remaining[0]
            if (
                flag not in (cls.MOVE_FLAG, cls.TO_FLAG, cls.CONTAINER_FLAG)
                or flag in found
                or len(remaining) < 2
                or not remaining[1].strip()
                or remaining[1].startswith("--")
            ):
                return None
            found[flag] = remaining[1]
            del remaining[:2]

        return found if cls.MOVE_FLAG in found and cls.TO_FLAG in found else None

    def __init__(self, request: CliCommandRequest) -> None:
        self._request: CliCommandRequest = request
        self._logger: LogRepositoryPort = NullLogRepository()
        self._log_strategy: Any = None

    @property
    def log_strategy(self) -> Any:
        return self._log_strategy

    def set_log_strategy(self, log_strategy: LogStrategyConfig) -> None:
        self._log_strategy = log_strategy
        self._logger = log_strategy.log_repository

    def check(self) -> bool:
        values: Optional[Dict[str, str]] = self.values(self._request.command_args)
        if values is None:
            return False

        container_path: Any = self._request.context.get_parameter_value("container_path")
        if not isinstance(container_path, str) or not container_path.strip():
            return False

        self._request.context.set_parameter_value(self.SOURCE_KEY, values[self.MOVE_FLAG])
        self._request.context.set_parameter_value(self.TARGET_KEY, values[self.TO_FLAG])

        return True

    def run(self) -> CommandResponse:
        """
        Drive the file move machine and report where the file went.
        """
        return FileMoveStateTransitionHandler(context=self._request.context, logger=self._logger).execute()
