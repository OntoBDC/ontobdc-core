from pathlib import Path
from typing import Optional

from rdflib import Graph, URIRef

from ontobdc.storage.adapter.bootstrap import (
    StorageBootstrap,
    StorageLayoutConstants,
)


def main(root_path: Optional[str] = None) -> int:
    """
    Describe the main storage in the index of the root.

    What the index already registers stays: a container created before the root was initialized is in it, and it
    would leave the storage if the file were written from scratch. An index that cannot be read is left as it is.
    """
    try:
        root: Path = StorageBootstrap.get_init_root_path(root_path=root_path)
        storage_file: Path = StorageBootstrap.get_storage_file_path(root)
        storage_file.parent.mkdir(parents=True, exist_ok=True)
        graph: Graph = StorageBootstrap.build_storage_graph(root)
        if storage_file.is_file():
            registered: Graph = Graph().parse(str(storage_file), format="turtle")
            registered.remove((URIRef(StorageLayoutConstants.STORAGE_IDENTIFIER), None, None))
            graph += registered
        graph.serialize(
            destination=storage_file,
            format="turtle",
        )
        return 0
    except Exception:
        return 1
