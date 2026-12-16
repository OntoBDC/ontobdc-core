from pathlib import Path, PurePosixPath
from typing import Any, List, Tuple

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.container.adapter.dataset import RegisteredDatasets


class FileMoveRequest:
    """
    What the move of a file or folder of a container reads from the context, and the rules that decide whether it may happen.

    ``file_move_source`` is what is moved and ``file_move_target`` the folder it goes into, both as paths relative to the
    container (``.`` is the container itself). What is moved keeps its name.
    """

    CONTAINER_KEY: str = "container_path"
    SOURCE_KEY: str = "file_move_source"
    TARGET_KEY: str = "file_move_target"

    @classmethod
    def container(cls, context: CliContextPort) -> Path:
        return Path(cls._text(context, cls.CONTAINER_KEY)).expanduser().resolve()

    @classmethod
    def source(cls, context: CliContextPort) -> str:
        return cls._text(context, cls.SOURCE_KEY)

    @classmethod
    def target(cls, context: CliContextPort) -> str:
        return cls._text(context, cls.TARGET_KEY)

    @classmethod
    def paths(cls, context: CliContextPort) -> Tuple[Path, Path]:
        """
        Where what is moved is, and where it ends up. The paths are resolved, nothing is checked.
        """
        container: Path = cls.container(context)
        source: Path = cls._inside(container, cls.source(context), "move")
        folder: Path = cls._inside(container, cls.target(context), "move into")

        return source, folder / source.name

    @classmethod
    def validate(cls, context: CliContextPort) -> Tuple[Path, Path]:
        """
        Check that the move may happen, and return where what is moved is and where it ends up.

        Raises:
            ValueError: it may not, and why.
        """
        container: Path = cls.container(context)
        source, destination = cls.paths(context)
        folder: Path = destination.parent

        if source == container:
            raise ValueError("The container itself cannot be moved.")
        if not source.exists():
            raise ValueError(f"There is nothing to move at {cls._relative(container, source)}.")
        if not folder.is_dir():
            raise ValueError(f"{cls._relative(container, folder)} is not a folder of the container.")
        cls._visible(container, source)
        cls._visible(container, folder)
        if source.is_dir() and (folder == source or source in folder.parents):
            raise ValueError(f"{cls._relative(container, source)} cannot be moved into itself.")
        if folder == source.parent:
            raise ValueError(f"{cls._relative(container, source)} is already in {cls._relative(container, folder)}.")
        if destination.exists():
            raise ValueError(f"{cls._relative(container, destination)} already exists.")
        cls._outside_datasets(container, source, folder)

        return source, destination

    @classmethod
    def relative(cls, context: CliContextPort, path: Path) -> str:
        return cls._relative(cls.container(context), path)

    @staticmethod
    def _relative(container: Path, path: Path) -> str:
        return path.relative_to(container).as_posix()

    @classmethod
    def _inside(cls, container: Path, text: str, action: str) -> Path:
        relative: PurePosixPath = PurePosixPath(text.replace("\\", "/"))
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"The path to {action} must be relative to the container and stay in it: {text}")

        return container.joinpath(*relative.parts).resolve() if relative.parts else container

    @staticmethod
    def _visible(container: Path, path: Path) -> None:
        part: str
        for part in path.relative_to(container).parts:
            if part.startswith("."):
                raise ValueError(f"{path.relative_to(container).as_posix()} is a hidden path, which holds what the container keeps of itself.")

    @classmethod
    def _outside_datasets(cls, container: Path, source: Path, folder: Path) -> None:
        """
        No file is moved out of a dataset, into one, or with one: a dataset is the folder of a container that keeps what
        its metadata says about it.
        """
        datasets: List[Path] = [dataset.resolve() for dataset in RegisteredDatasets.of(container)]
        dataset: Path
        for dataset in datasets:
            if source == dataset or dataset in source.parents:
                raise ValueError(f"{cls._relative(container, source)} is in a dataset, and nothing is moved out of a dataset.")
            if source in dataset.parents:
                raise ValueError(f"{cls._relative(container, source)} holds a dataset, and a dataset is not moved.")
            if folder == dataset or dataset in folder.parents:
                raise ValueError(f"{cls._relative(container, folder)} is in a dataset, and nothing is moved into a dataset.")

    @staticmethod
    def _text(context: CliContextPort, key: str) -> str:
        value: Any = context.get_parameter_value(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Required parameter is missing: {key}")

        return value.strip()
