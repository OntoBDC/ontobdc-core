from typing import Any, ClassVar, Dict, List, Tuple, Type

from ontobdc.context import DESCRIPTION
from ontobdc.cli.adapter.tree import CommandTreeAdapter
from ontobdc.cli.adapter.logger import NullLogRepository
from ontobdc.shared.adapter.loader import CommandLoader
from ontobdc.cli.domain.port.logger import LoggerAwarePort, LogRepositoryPort
from ontobdc.cli.domain.model.logger import LogStrategyConfig
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import HelpCommandResponse


class ContextBaseCommand(CliCommandPort, LoggerAwarePort):
    """
    Command shown by ``ontobdc context`` with no arguments.

    Context operations always act on a container's files, so there is nothing
    this component can do with no arguments other than say what it answers to.
    """

    METADATA: CliCommandMetadata = CliCommandMetadata(
        id="context_base",
        logical_component="context",
        description=DESCRIPTION["en"],
        depends_on=None,
        arguments=[
            {
                "accepts": ["--help", "-h"],
                "description": "Print the tree of commands registered under the ``context`` logical component of OntoBDC.",
            },
        ],
    )

    COMPONENT: ClassVar[str] = "context"
    EXECUTABLE: ClassVar[str] = "ontobdc"
    ROOT_PACKAGE: ClassVar[str] = "ontobdc"
    HELP_FLAGS: ClassVar[List[str]] = ["--help", "-h"]

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """
        Match the bare component and its help flags at the routing stage.
        """
        if not args or args[0] != ContextBaseCommand.COMPONENT:
            return False

        return len(args) == 1 or (
            len(args) == 2 and args[1] in ContextBaseCommand.HELP_FLAGS
        )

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
        """
        Check if the command is valid.
        Returns True if the command is valid, False otherwise.
        """
        command_args: List[str] = self._request.command_args

        return not command_args or (
            len(command_args) == 1 and command_args[0] in self.HELP_FLAGS
        )

    def run(self) -> HelpCommandResponse:
        """
        List what the context component answers to.
        """
        # Scoped to this component on purpose: a user who typed the
        # component name is asking what it answers to, not what the whole
        # executable offers.
        component_commands: List[Tuple[str, Type[CliCommandPort]]] = [
            (self.COMPONENT, command_class)
            for command_class in CommandLoader(
                self.COMPONENT,
                self._logger,
                root_package=self.ROOT_PACKAGE,
            ).get_all()
        ]
        adapter: CommandTreeAdapter = CommandTreeAdapter(
            logger=self._logger,
            root_package=self.ROOT_PACKAGE,
            executable=self.EXECUTABLE,
            command_classes=component_commands,
        )

        content: Dict[str, Any] = {
            "Usage": f"{self.EXECUTABLE} {self.COMPONENT} [flags/parameters]",
            "Commands": adapter.catalog(),
        }

        return HelpCommandResponse(
            title="Context Commands",
            description="Available context commands and options.",
            content=content,
        )
