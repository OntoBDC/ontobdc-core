import os
from pathlib import Path
from typing import Dict, List, Tuple

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF

from ontobdc.shared.domain.vocabulary import CT, OBDC
from ontobdc.storage.adapter.bootstrap import StorageBootstrap


class ContainerScan:
    """
    Finds the containers on a tree of folders, whether or not any storage index registers them.

    A folder is a container when it carries the metadata file of one. The tree is walked from the root down, without
    following links and without entering hidden folders; a container is not searched for inside a dataset, because a
    dataset carries no metadata file of a container. A container that cannot be read, or a folder that cannot be listed,
    does not stop the scan: it is answered in the list of the ones that failed, with why.
    """

    @classmethod
    def scan(cls, root_path: Path) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
        """
        The containers under the root, each as its name, its description and its path relative to the root (``.`` for the
        root itself), sorted by path; and the failures, each as a path and an error.

        Raises:
            NotADirectoryError: the root is not a folder.
        """
        root: Path = root_path.expanduser().resolve()
        if not root.is_dir():
            raise NotADirectoryError(f"The root of the scan is not a folder: {root}.")

        containers: List[Dict[str, str]] = []
        failed: List[Dict[str, str]] = []

        def unreadable(error: OSError) -> None:
            failed.append({"path": cls._relative(root, Path(str(error.filename))), "error": str(error)})

        for directory, directory_names, _ in os.walk(root, topdown=True, onerror=unreadable, followlinks=False):
            directory_names[:] = sorted(name for name in directory_names if not name.startswith("."))
            folder: Path = Path(directory)
            if not StorageBootstrap.get_container_storage_file_path(folder).is_file():
                continue
            try:
                containers.append(cls._container(root, folder))
            except (OSError, ValueError) as error:
                failed.append({"path": cls._relative(root, folder), "error": str(error)})

        return sorted(containers, key=lambda container: container["path"]), failed

    @classmethod
    def _container(cls, root: Path, folder: Path) -> Dict[str, str]:
        """
        What the metadata file of the container says of it.

        Raises:
            ValueError: the file does not describe exactly one container, or the container has no title.
            OSError: the file cannot be read.
        """
        file: Path = StorageBootstrap.get_container_storage_file_path(folder)
        graph: Graph = Graph()
        try:
            graph.parse(str(file), format="turtle")
        except OSError:
            raise
        except Exception as error:
            raise ValueError(f"The metadata of the container is not valid Turtle: {error}") from error

        subjects: List[URIRef] = [
            subject for subject in graph.subjects(RDF.type, OBDC.DataContainer) if isinstance(subject, URIRef)
        ]
        if len(subjects) != 1:
            raise ValueError(f"The metadata of the container describes {len(subjects)} containers, expected exactly one.")

        titles: List[str] = [str(title) for title in graph.objects(subjects[0], DCTERMS.title)]
        if not titles:
            raise ValueError("The container has no title.")
        descriptions: List[str] = [str(description) for description in graph.objects(subjects[0], CT.description)]

        return {
            "name": titles[0],
            "description": descriptions[0] if descriptions else "",
            "path": cls._relative(root, folder),
        }

    @staticmethod
    def _relative(root: Path, path: Path) -> str:
        """The path relative to the root, in POSIX form; ``.`` for the root itself."""
        try:
            return path.resolve().relative_to(root).as_posix()
        except ValueError:
            return str(path)
