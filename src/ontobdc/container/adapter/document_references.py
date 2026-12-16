import re
from pathlib import Path
from typing import Dict, List, Pattern

from ontobdc.container.adapter.dataset import RegisteredDatasets
from ontobdc.container.adapter.document_iri import ContainerDocumentIri


class DocumentReferences:
    """
    The references to the files of a container as documents, which the datasets keep by the IRI of each document (the
    rows of the entities that relate documents, the linksets that tie a data source to the documents it was made on, the
    days that relate the files of their date), and which name a file by its path.

    A file that moves is another IRI, so what refers to the old one has to say the new one. A folder that moves takes the
    IRI of every file in it with it.
    """

    #: What a reference is made of: the text files of the datasets.
    SUFFIXES: List[str] = [".csv", ".ttl"]

    @classmethod
    def repoint(cls, container_path: Path, old_path: str, new_path: str) -> Dict[str, int]:
        """
        Make every reference of the datasets of the container to the document at ``old_path`` (or to a document in it, when
        it is a folder) refer to the one at ``new_path``, and say how many references each file had.
        """
        container: Path = container_path.expanduser().resolve()
        old: str = str(ContainerDocumentIri.of(container, container / old_path))
        new: str = str(ContainerDocumentIri.of(container, container / new_path))
        # The IRI is followed by the end of what names it, or by the path of a file below it: not by more of a name.
        pattern: Pattern[str] = re.compile(re.escape(old) + r"""(?=$|[/\s,;"'<>\])|])""")

        changed: Dict[str, int] = {}
        for dataset in sorted(set(RegisteredDatasets.of(container))):
            for file in sorted(dataset.rglob("*")):
                if not file.is_file() or file.suffix.lower() not in cls.SUFFIXES:
                    continue
                text: str = file.read_text(encoding="utf-8")
                replaced, count = pattern.subn(new, text)
                if count:
                    file.write_text(replaced, encoding="utf-8")
                    changed[file.relative_to(container).as_posix()] = count

        return changed
