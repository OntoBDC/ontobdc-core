import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Pattern

from PIL import Image
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, XSD

from ontobdc.container.adapter.dataset import DatasetTitleRepository
from ontobdc.container.adapter.document_iri import ContainerDocumentIri
from ontobdc.container.plugin.check.is_dataset_container_index_ready.hotfix import main as index_dataset_in_container
from ontobdc.container.plugin.check.is_dataset_metadata_ready.hotfix import main as create_dataset_metadata
from ontobdc.container.plugin.check.is_dataset_structure_valid.hotfix import main as create_dataset_structure
from ontobdc.shared.domain.vocabulary import OBDC
from ontobdc.storage.adapter.bootstrap import StorageBootstrap
from ontobdc.storage.adapter.crate_file_history import CrateFileHistory
from ontobdc.storage.domain.model.file_history import FileHistory, FileHistoryEntry


@dataclass(frozen=True)
class Conversion:
    """
    A conversion of the files of one extension into their alternative: how the copy is named after the SHA-256 of the original,
    the mode it is an alternative in, the file of ``payload/triple`` that says it, and how the file is converted.
    """

    # The extension of the files that are converted, in lower case.
    source_extension: str
    # The name of the converted file in the dataset, from the SHA-256 of the original.
    name_of: Callable[[str], str]
    # What the names this conversion makes look like, which is all it takes out of the dataset.
    name_pattern: Pattern[str]
    mode: URIRef
    triple_file: str
    # Writes the conversion of the file at the first path into the second.
    convert: Callable[[Path, Path], None]


class AlternativeFilesDataset:
    """
    The hidden dataset ``.__alternative_files__`` of a container, where the converted copies of its files are kept, without
    folders, in ``payload/document``, and the triples that describe them, in ``payload/triple``, a file for each mode: of each
    copy, of which document it is an alternative, in which mode and how much it weighs, in bytes. Every conversion
    reads the originals from the RO-Crate of the container and writes only what is its own.
    """

    NAME: str = ".__alternative_files__"
    TITLE: str = "Alternative files"

    def __init__(self, container_path: Path, root_path: Path) -> None:
        self._container: Path = container_path.expanduser().resolve()
        self._root: Path = root_path.expanduser().resolve()
        self._path: Path = self._container / self.NAME
        self._documents: Path = self._path / "payload" / "document"

    def catalog(self, conversion: Conversion) -> Dict[str, Any]:
        """
        Converts the files the conversion is for into the dataset, when their copy is not in it, takes out the copies of the
        conversion that no file asks for, and writes its triples. The copy is named after the content of the original, so a
        copy there is not made again, and files of the same content have the one. A file that cannot be converted is told in
        ``skipped``, and the others go on. The dataset is made when there is a copy to keep, not before.

        Raises:
            FileNotFoundError: the container has no RO-Crate.
        """
        skipped: List[Dict[str, str]] = []
        originals: Dict[str, List[str]] = self._originals(conversion.source_extension)
        planned: Dict[str, List[str]] = {}
        sha: str
        path: str
        for sha, paths in originals.items():
            planned[conversion.name_of(sha)] = paths
        if not planned and not self._path.is_dir():
            return self._result([], [], skipped, 0)

        self._ready()
        converted: List[str] = []
        name: str
        for name, paths in sorted(planned.items()):
            target: Path = self._documents / name
            if target.exists():
                continue
            partial: Path = target.with_name(f".{target.name}.partial")
            try:
                conversion.convert(self._container / paths[0], partial)
                partial.replace(target)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                partial.unlink(missing_ok=True)
                skipped.append({"file": paths[0], "reason": str(error)})
                continue
            converted.append(name)

        removed: List[str] = []
        existing: Path
        for existing in sorted(self._documents.iterdir()):
            if conversion.name_pattern.fullmatch(existing.name) and existing.name not in planned:
                existing.unlink()
                removed.append(existing.name)

        kept: Dict[str, List[str]] = {name: paths for name, paths in planned.items() if (self._documents / name).is_file()}
        self._write_triples(conversion, kept)

        return self._result(converted, removed, skipped, len(kept))

    @staticmethod
    def _result(converted: List[str], removed: List[str], skipped: List[Dict[str, str]], triples: int) -> Dict[str, Any]:
        return {"converted": converted, "removed": removed, "skipped": skipped, "triples": triples}

    def _originals(self, extension: str) -> Dict[str, List[str]]:
        """
        The files of the container of the extension, by the SHA-256 of their content, as the RO-Crate states it: the paths of
        the ones that have it. The files that are gone, and the ones in a folder that starts with a dot, are not there.

        Raises:
            FileNotFoundError: the container has no RO-Crate.
        """
        crate_file: Path = StorageBootstrap.get_container_crate_metadata_file_path(self._container)
        if not crate_file.is_file():
            raise FileNotFoundError(f"The container has no RO-Crate: {crate_file}")

        originals: Dict[str, List[str]] = {}
        histories: Dict[str, FileHistory] = CrateFileHistory.read(CrateFileHistory.read_document(crate_file))
        path: str
        history: FileHistory
        for path, history in sorted(histories.items()):
            entry: Any = history.last_at(path)
            posix: PurePosixPath = PurePosixPath(path)
            if entry is None or entry.missing_since is not None or any(part.startswith(".") for part in posix.parts):
                continue
            if posix.suffix.lower() != f".{extension}":
                continue
            originals.setdefault(entry.sha256, []).append(path)

        return originals

    def _ready(self) -> None:
        """
        Makes the dataset when it is not there, as the hidden dataset of the InfoBIM project is made: its metadata without a type
        of entity, its folders, its title and its place in the index of the container.

        Raises:
            RuntimeError: a step of making it failed.
        """
        if create_dataset_metadata(dataset_path=str(self._path), root_path=str(self._root)) != 0:
            raise RuntimeError(f"The metadata of the dataset {self._path} could not be written.")
        if create_dataset_structure(dataset_path=str(self._path), root_path=str(self._root)) != 0:
            raise RuntimeError(f"The folders of the dataset {self._path} could not be made.")
        DatasetTitleRepository(self._path).write_title(self.TITLE)
        if index_dataset_in_container(dataset_path=str(self._path), root_path=str(self._root)) != 0:
            raise RuntimeError(f"The dataset {self._path} could not be indexed in its container.")

    def _write_triples(self, conversion: Conversion, kept: Dict[str, List[str]]) -> None:
        """The triples of the copies of the conversion, in its file, which is not there when there is no copy."""
        triple_file: Path = self._path / "payload" / "triple" / conversion.triple_file
        if not kept:
            triple_file.unlink(missing_ok=True)
            return

        graph: Graph = Graph()
        graph.bind("obdc", OBDC)
        graph.bind("xsd", XSD)
        name: str
        paths: List[str]
        for name, paths in sorted(kept.items()):
            alternative: URIRef = ContainerDocumentIri.of(self._container, self._documents / name)
            graph.add((alternative, RDF.type, OBDC.AlternativeFile))
            graph.add((alternative, OBDC.alternativeMode, conversion.mode))
            graph.add((alternative, OBDC.weight, Literal((self._documents / name).stat().st_size, datatype=XSD.integer)))
            original: str
            for original in paths:
                graph.add((alternative, OBDC.alternativeOf, ContainerDocumentIri.of(self._container, self._container / original)))

        triple_file.write_text(graph.serialize(format="turtle"), encoding="utf-8")
