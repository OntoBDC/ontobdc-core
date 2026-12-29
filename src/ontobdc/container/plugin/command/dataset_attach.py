from pathlib import Path
from typing import Any, ClassVar, List, Optional

from ontobdc.cli.domain.exception.command import CliCommandArgumentException
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.container.adapter.dataset import RegisteredDatasets
from ontobdc.container.plugin.check.is_dataset_container_index_ready.check import (
    main as check_dataset_container_index_ready,
)
from ontobdc.container.plugin.check.is_dataset_container_index_ready.hotfix import (
    main as hotfix_dataset_container_index_ready,
)
from ontobdc.container.plugin.check.is_dataset_metadata_ready.hotfix import (
    main as hotfix_dataset_metadata_ready,
)
from ontobdc.container.plugin.machine.container_refresh.machine import (
    ContainerRefreshStateTransitionHandler,
)
from ontobdc.storage.adapter.bootstrap import StorageBootstrap


class ContainerAttachDatasetCommand(CliCommandPort):
    """
    Command for attaching a dataset a container holds and does not register: ``ontobdc container --attach-dataset
    <folder> [--container <id-or-path>]``. It is the counterpart of ``--delete-dataset`` and, for a dataset, what
    ``--attach`` is for a container.

    The dataset is a folder directly in the container that carries the metadata of a dataset, typically one copied
    from another container. Attaching makes the dataset the container's own: its metadata is rewritten to say that it
    belongs to this container (its title, its creation time and the types of its entities are kept), the container
    registers it, and the refresh pipeline runs on top so the datasets, the data package and the RO-Crate agree with
    what the container holds now.
    """

    METADATA = CliCommandMetadata(
        id="ct_attach_dataset",
        logical_component="container",
        description="Attach a dataset a selected container holds and does not register.",
        arguments=[
            {
                "accepts": ["--attach-dataset"],
                "valued": True,
                "parameter": "dataset_folder",
                "description": "Name of the folder of the dataset, which is directly in the container.",
                "type": "str",
            },
            {
                "accepts": ["--container"],
                "optional": True,
                "valued": True,
                "parameter": "container",
                "description": (
                    "Select the container that holds the dataset, by storage identifier or filesystem path. "
                    "Optional: when omitted, the container is resolved from the current working directory."
                ),
                "type": "str",
            },
        ],
    )

    CONTAINER_FLAG: ClassVar[str] = "--container"
    DATASET_FLAG: ClassVar[str] = "--attach-dataset"

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """Match the dataset attach command at the CLI routing stage."""
        if not args or args[0] != "container":
            return False

        return ContainerAttachDatasetCommand._values(args[1:]) is not None

    def __init__(self, request: CliCommandRequest) -> None:
        self._request: CliCommandRequest = request

    def check(self) -> bool:
        return self._values(self._request.command_args) is not None

    @staticmethod
    def _values(scoped_args: List[str]) -> Optional[str]:
        """
        The folder of the dataset these scoped args attach, or None when they do not attach one. ``--attach-dataset``
        is required and takes the folder; ``--container`` is optional, in any order.
        """
        remaining: List[str] = list(scoped_args)
        container_at: int = remaining.index(ContainerAttachDatasetCommand.CONTAINER_FLAG) if ContainerAttachDatasetCommand.CONTAINER_FLAG in remaining else -1
        if container_at != -1:
            if container_at + 1 >= len(remaining):
                return None
            del remaining[container_at:container_at + 2]

        if ContainerAttachDatasetCommand.DATASET_FLAG not in remaining:
            return None
        dataset_at: int = remaining.index(ContainerAttachDatasetCommand.DATASET_FLAG)
        if dataset_at + 1 >= len(remaining) or not remaining[dataset_at + 1].strip():
            return None
        folder: str = remaining[dataset_at + 1].strip()
        del remaining[dataset_at:dataset_at + 2]

        return None if remaining else folder

    def run(self) -> CommandResponse:
        """
        Make the folder a dataset of the container, then refresh the container.

        Raises:
            CliCommandArgumentException: the folder is not a folder of the container that carries a dataset's
                metadata, or the container registers it already, or its metadata or register cannot be written.
        """
        folder: Optional[str] = self._values(self._request.command_args)
        if folder is None:
            raise CliCommandArgumentException("A dataset folder is required after --attach-dataset.")

        container_value: Any = self._request.context.get_parameter_value("container_path")
        if not isinstance(container_value, str) or not container_value.strip():
            raise CliCommandArgumentException("Required parameter is missing: container_path")
        container_path: Path = Path(container_value).expanduser().resolve()
        root_path: str = str(self._request.context.root_path).strip()

        dataset_path: Path = (container_path / folder).resolve()
        if dataset_path.parent != container_path or not dataset_path.is_dir():
            raise CliCommandArgumentException(f"{folder} is not a folder directly in the container {container_path}.")
        if not StorageBootstrap.get_dataset_storage_file_path(dataset_path).is_file():
            raise CliCommandArgumentException(f"The folder {dataset_path} carries no metadata of a dataset, so it is not one to attach.")
        if dataset_path in RegisteredDatasets.of(container_path):
            raise CliCommandArgumentException(f"The container {container_path} registers the dataset {dataset_path} already.")

        if hotfix_dataset_metadata_ready(dataset_path=str(dataset_path), root_path=root_path) != 0:
            raise CliCommandArgumentException(f"The metadata of the dataset {dataset_path} could not be made its container's own.")
        if hotfix_dataset_container_index_ready(dataset_path=str(dataset_path), root_path=root_path) != 0:
            raise CliCommandArgumentException(f"The container {container_path} could not register the dataset {dataset_path}.")
        if check_dataset_container_index_ready(dataset_path=str(dataset_path), root_path=root_path) != 0:
            raise CliCommandArgumentException(f"The register of the container {container_path} is still wrong about the dataset {dataset_path}.")

        refresh: CommandResponse = ContainerRefreshStateTransitionHandler(context=self._request.context).execute()
        content: dict = dict(refresh.content or {})
        content.update({"dataset_path": str(dataset_path), "container_path": str(container_path)})

        return CommandResponse(
            title="Dataset Attached",
            description=f"Dataset '{dataset_path.name}' is registered in the container; {refresh.description or ''}".strip(),
            content=content,
            severity=refresh.severity,
        )
