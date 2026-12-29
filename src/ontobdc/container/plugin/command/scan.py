from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional

from ontobdc.cli.domain.exception.command import CliCommandArgumentException
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.container.adapter.container_scan import ContainerScan


class ContainerScanCommand(CliCommandPort):
    """
    Scan a tree of folders for containers: ``ontobdc container --scan [--root <folder>]``.

    Unlike ``--list``, which answers the containers a storage index registers, the scan looks at the disk: it finds
    every folder that carries the metadata of a container, registered or not, and answers each one's name, its
    description and its path relative to the root of the scan. A container that cannot be read is answered apart,
    with why, and the others are still listed.
    """

    METADATA = CliCommandMetadata(
        id="ct_scan",
        logical_component="container",
        description="Scan a tree of folders for containers and answer their name, description and relative path.",
        arguments=[
            {
                "accepts": ["--scan"],
                "description": "Scan the tree of folders for containers.",
                "usage": "ontobdc container --scan [--root <folder>]",
            },
            {
                "accepts": ["--root"],
                "valued": True,
                "optional": True,
                "parameter": "scan_root",
                "description": "The folder the scan starts from. When omitted, the current working directory.",
                "type": "str",
            },
        ],
    )

    COMPONENT: ClassVar[str] = "container"
    SCAN_FLAG: ClassVar[str] = "--scan"
    ROOT_FLAG: ClassVar[str] = "--root"

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """Match the scan at the CLI routing stage."""
        if not args or args[0] != ContainerScanCommand.COMPONENT:
            return False

        return ContainerScanCommand.root_of(args[1:]) is not False

    @staticmethod
    def root_of(scoped_args: List[str]) -> Any:
        """
        The folder these scoped args scan, None for the current directory, or False when they are not a scan:
        ``--scan`` once and, optionally, ``--root`` with a value, in any order.
        """
        remaining: List[str] = list(scoped_args)
        if remaining.count(ContainerScanCommand.SCAN_FLAG) != 1:
            return False
        remaining.remove(ContainerScanCommand.SCAN_FLAG)
        if not remaining:
            return None
        if len(remaining) != 2 or remaining[0] != ContainerScanCommand.ROOT_FLAG:
            return False
        value: str = remaining[1].strip()

        return value if value and not value.startswith("--") else False

    def __init__(self, request: CliCommandRequest) -> None:
        self._request: CliCommandRequest = request

    def check(self) -> bool:
        return self.root_of(self._request.command_args) is not False

    def run(self) -> CommandResponse:
        """
        Scan from the root, or from the current directory when none is given.

        Raises:
            CliCommandArgumentException: the root is not a folder.
        """
        stated: Any = self.root_of(self._request.command_args)
        root: Path = Path(stated).expanduser().resolve() if isinstance(stated, str) else Path.cwd().resolve()
        try:
            containers, failed = ContainerScan.scan(root)
        except NotADirectoryError as error:
            raise CliCommandArgumentException(str(error)) from error

        return self.respond(root, containers, failed, "container")

    @staticmethod
    def respond(root: Path, items: List[Dict[str, str]], failed: List[Dict[str, str]], noun: str) -> CommandResponse:
        """The answer of a scan: what was found, and apart from it what could not be read."""
        description: str = f"Found {len(items)} {noun}(s) under {root}."
        content: Dict[str, Any] = {"root": str(root), "containers": items}
        severity: Optional[str] = None
        if failed:
            description = f"{description} {len(failed)} could not be read."
            content["failed"] = failed
            severity = "WARNING"

        return CommandResponse(title="Container Scan", description=description, content=content, severity=severity)
