from typing import Any, ClassVar, List

from ontobdc.cli.adapter.logger import NullLogRepository
from ontobdc.cli.domain.port.logger import LoggerAwarePort, LogRepositoryPort
from ontobdc.cli.domain.model.logger import LogStrategyConfig
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.container.plugin.machine.container_refresh.machine import (
    ContainerRefreshStateTransitionHandler,
)
from ontobdc.container.plugin.machine.container_refresh.port import (
    ContainerRefreshStateTransitionHandlerPort,
)


class ContainerRefreshCommand(CliCommandPort, LoggerAwarePort):
    """
    Command for bringing a registered container back in line with its files.

    Refreshing reads what the container actually holds and rewrites what
    describes it: the datasets it indexes, the datapackage that lists its
    resources, and the RO-Crate. It changes no data of its own — a user who
    wants to write values into the container metadata uses
    ``container --update <source>`` instead.
    """

    METADATA: CliCommandMetadata = CliCommandMetadata(
        id="ct_refresh",
        logical_component="container",
        description="Refresh a registered container from the files it holds.",
        arguments=[
            {
                "accepts": ["--refresh"],
                "valued": False,
                "description": "Rebuild the datasets, the Data Package and the RO-Crate of the container from the files it holds.",
                "type": "bool",
            },
            {
                "accepts": [
                    "--config",
                ],
                "optional": True,
                "valued": True,
                "parameter": "config",
                "description": (
                    "The config of the application, as text (YAML or "
                    "JSON), whose constraints the refresh replicates into "
                    "the config of the container, replacing what it held. "
                    "When omitted, the config of the container is left as "
                    "it is."
                ),
                "type": "str",
            },
            {
                "accepts": [
                    "--container",
                ],
                "optional": True,
                "valued": True,
                "parameter": "container",
                "description": (
                    "Select which container to refresh, by storage "
                    "identifier or filesystem path. When omitted, the "
                    "container is resolved from the current working "
                    "directory. Refreshing rebuilds datasets, datapackage "
                    "and RO-Crate from the files the container actually "
                    "holds; it never writes values into metadata fields."
                ),
                "type": "str",
            },
        ],
    )

    REFRESH_FLAG: ClassVar[str] = "--refresh"
    CONTAINER_FLAG: ClassVar[str] = "--container"
    CONFIG_FLAG: ClassVar[str] = "--config"

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """
        Match the container refresh command at the CLI routing stage.
        """
        if not args or args[0] != "container":
            return False

        return ContainerRefreshCommand._matches(args[1:])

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
        if not self._matches(self._request.command_args):
            return False

        container_path: Any = self._request.context.get_parameter_value(
            "container_path"
        )

        return isinstance(container_path, str) and bool(container_path.strip())

    @staticmethod
    def _matches(scoped_args: List[str]) -> bool:
        """
        Report whether these scoped args are --refresh with an optional
        --container <id-or-path> and an optional --config <body>, in any order.

        The selector and the action are independent flags, not positions --
        a user (or an automated caller filling in --container on their
        behalf) should be free to write either one first.
        """
        if ContainerRefreshCommand.REFRESH_FLAG not in scoped_args:
            return False

        remaining: List[str] = list(scoped_args)
        remaining.remove(ContainerRefreshCommand.REFRESH_FLAG)
        seen: List[str] = []
        while remaining:
            flag: str = remaining[0]
            if (
                len(remaining) < 2
                or flag not in (ContainerRefreshCommand.CONTAINER_FLAG, ContainerRefreshCommand.CONFIG_FLAG)
                or flag in seen
                or not remaining[1].strip()
            ):
                return False

            seen.append(flag)
            del remaining[:2]

        return True

    def run(self) -> CommandResponse:
        """
        Drive the selected container through the refresh pipeline.
        """
        handler: ContainerRefreshStateTransitionHandlerPort = (
            ContainerRefreshStateTransitionHandler(
                context=self._request.context,
                logger=self._logger,
            )
        )

        return handler.execute()
