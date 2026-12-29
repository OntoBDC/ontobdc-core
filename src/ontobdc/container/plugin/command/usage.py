from pathlib import Path
from typing import Any, ClassVar, Dict, List

from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.storage.adapter.container_file_repository import ContainerFileRepository


class ContainerUsageCommand(CliCommandPort):
    """
    Report the space a container uses: the sum of the sizes of the files it publishes, and how much of it each type of
    file takes, the type being the extension of the file.

    The files are the ones the container publishes, as the repository of its files lists them: not the ones in the
    directories of its own metadata (the ones that start with a dot, where the alternative files are), not the datasets
    of their own, and not the surface it generates.
    """

    METADATA: CliCommandMetadata = CliCommandMetadata(
        id="ct_usage",
        logical_component="container",
        description="Report the space a container uses, in total and by type of file.",
        arguments=[
            {
                "accepts": ["--container"],
                "optional": True,
                "valued": True,
                "parameter": "container",
                "description": (
                    "Select which container to measure, by storage identifier or filesystem path. When omitted, the "
                    "container is resolved from the current working directory."
                ),
                "type": "str",
            },
            {
                "accepts": ["--usage"],
                "description": (
                    "Print the number of files the container publishes and their size, in total and for each "
                    "extension, the biggest first."
                ),
            },
        ],
    )

    USAGE_FLAG: ClassVar[str] = "--usage"
    CONTAINER_FLAG: ClassVar[str] = "--container"
    NO_EXTENSION: ClassVar[str] = ""
    UNITS: ClassVar[List[str]] = ["B", "KB", "MB", "GB", "TB"]

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """
        Match the container usage command at the CLI routing stage.
        """
        if not args or args[0] != "container":
            return False

        return ContainerUsageCommand._matches(args[1:])

    def __init__(self, request: CliCommandRequest) -> None:
        self._request: CliCommandRequest = request

    def check(self) -> bool:
        """
        Check that the arguments are --usage, and that a container was found to measure.
        """
        if not self._matches(self._request.command_args):
            return False

        container_path: Any = self._request.context.get_parameter_value("container_path")

        return isinstance(container_path, str) and bool(container_path.strip())

    @staticmethod
    def _matches(scoped_args: List[str]) -> bool:
        """
        Report whether these scoped args are --usage with an optional --container <id-or-path>, in any order.
        """
        if ContainerUsageCommand.USAGE_FLAG not in scoped_args:
            return False

        remaining: List[str] = list(scoped_args)
        remaining.remove(ContainerUsageCommand.USAGE_FLAG)
        if not remaining:
            return True

        return (
            len(remaining) == 2
            and remaining[0] == ContainerUsageCommand.CONTAINER_FLAG
            and bool(remaining[1].strip())
        )

    def run(self) -> CommandResponse:
        """
        Sum the files of the container, in total and by extension.
        """
        container_path: Any = self._request.context.get_parameter_value("container_path")
        if not isinstance(container_path, str):
            raise TypeError(f"Container path must be a string, got {type(container_path).__name__}.")

        files: ContainerFileRepository = ContainerFileRepository(Path(container_path))
        by_extension: Dict[str, Dict[str, int]] = {}
        for relative in files.list():
            size: Any = files.size(relative)
            # A file that vanished since it was listed holds no space any more.
            if size is None:
                continue
            extension: str = Path(relative).suffix.lower()
            kept: Dict[str, int] = by_extension.setdefault(extension, {"files": 0, "bytes": 0})
            kept["files"] += 1
            kept["bytes"] += size

        types: List[Dict[str, Any]] = sorted(
            (
                {"extension": extension, "files": kept["files"], "bytes": kept["bytes"]}
                for extension, kept in by_extension.items()
            ),
            key=lambda item: (-item["bytes"], item["extension"]),
        )
        total_files: int = sum(item["files"] for item in types)
        total_bytes: int = sum(item["bytes"] for item in types)

        return CommandResponse(
            title="Container Usage",
            description=f"The container publishes {total_files} files, {self._human(total_bytes)} in all.",
            content={
                "total_files": total_files,
                "total_bytes": total_bytes,
                "types": [{**item, "size": self._human(item["bytes"])} for item in types],
            },
        )

    @classmethod
    def _human(cls, size: int) -> str:
        """The size in the biggest unit that keeps it above one, with a decimal."""
        value: float = float(size)
        unit: int = 0
        while value >= 1024 and unit < len(cls.UNITS) - 1:
            value /= 1024
            unit += 1
        return f"{int(value)} {cls.UNITS[unit]}" if unit == 0 else f"{value:.1f} {cls.UNITS[unit]}"
