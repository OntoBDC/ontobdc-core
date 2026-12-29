from typing import Any, ClassVar, Dict, List, Optional, Tuple, Type

from ontobdc.cli.adapter.tree import CommandTreeAdapter
from ontobdc.cli.adapter.logger import NullLogRepository
from ontobdc.cli.adapter.diagnosis import CommandArgumentDiagnosis
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.port.logger import LogRepositoryPort
from ontobdc.cli.domain.port.suggestion import CommandSuggestionPort


class CommandSuggestionAdapter(CommandSuggestionPort):
    """
    Answers a rejected invocation from the commands the executable has.

    The catalog is the one the help is drawn from, so what is said is always
    a form the CLI really accepts, and a command added later is covered
    without anyone maintaining a list. A command that hands its arguments to
    commands kept elsewhere declares their loader
    (``PROXIED_COMMAND_LOADER``), and those are the ones read.
    """

    NO_EXECUTABLE_ALIASES: ClassVar[Tuple[str, ...]] = ()

    def __init__(
        self,
        executable: str = "ontobdc",
        root_package: str = "ontobdc",
        executable_aliases: Tuple[str, ...] = NO_EXECUTABLE_ALIASES,
        logger: Optional[LogRepositoryPort] = None,
    ) -> None:
        self._executable: str = executable
        self._root_package: str = root_package
        self._executable_aliases: Tuple[str, ...] = executable_aliases
        self._logger: LogRepositoryPort = logger or NullLogRepository()
        self._catalog: Optional[List[Dict[str, Any]]] = None

    @property
    def executable(self) -> str:
        return self._executable

    def problems(self, command_args: List[str]) -> List[str]:
        return self._diagnosis(command_args).problems()

    def suggest(self, command_args: List[str]) -> List[str]:
        return self._diagnosis(command_args).suggestions()

    def usage(self, command_args: List[str]) -> List[str]:
        return self._diagnosis(command_args).usage()

    def examples(self, command_args: List[str]) -> List[Dict[str, str]]:
        return self._diagnosis(command_args).examples()

    def _diagnosis(self, command_args: List[str]) -> CommandArgumentDiagnosis:
        if self._catalog is None:
            self._catalog = self._read_catalog()

        return CommandArgumentDiagnosis(self._executable, self._catalog, command_args)

    def _read_catalog(self) -> List[Dict[str, Any]]:
        """
        Return every command the executable answers to, those behind a proxy in the place of the proxy.
        """
        commands: List[Tuple[str, Type[CliCommandPort]]] = []
        for module, command_classes in self._tree(()).discover().items():
            for command_class in command_classes:
                loader: Any = getattr(command_class, "PROXIED_COMMAND_LOADER", None)
                if loader is None:
                    commands.append((module, command_class))
                    continue
                commands.extend((module, proxied) for proxied in loader(self._logger).get_all())

        return self._tree(tuple(commands)).catalog()

    def _tree(self, command_classes: Tuple[Tuple[str, Type[CliCommandPort]], ...]) -> CommandTreeAdapter:
        return CommandTreeAdapter(
            logger=self._logger,
            root_package=self._root_package,
            executable=self._executable,
            command_classes=command_classes,
            executable_aliases=self._executable_aliases,
        )
