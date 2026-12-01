from pathlib import Path
from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.adapter.parameter import RequiredParameter
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.context.adapter.alternative_files import AlternativeFilesDataset
from ontobdc.context.adapter.heic_conversion import HEIC_TO_PNG
from ontobdc.context.plugin.machine.alternative_files_catalog.state import AlternativeFilesCatalogProcessState


class HeicPngConvertedCapability(TransactionCapability):
    """
    Converts each HEIC file of the container into a PNG, which is opened in its place, in the hidden dataset ``.__alternative_files__``.
    """

    METADATA = CapabilityMetadata(
        id=(
            "org.ontobdc.context.plugin.capability.transformation.target."
            "heic_png_converted"
        ),
        version="1.0.0",
        name="HEIC Converted To PNG",
        description="Convert each HEIC file of the container into a PNG in its dataset of alternative files, named after the hash of the HEIC, and describe it with triples.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["container", "alternative", "file", "heic", "convert", "write"],
        supported_languages=["en", "pt-br"],
        input_schema={"properties": {}},
        output_schema={"properties": {}},
        log_message={
            "info": {"en": "The HEIC files of the container were converted to PNG."},
            "debug_entry": {"en": "Converting the HEIC files of the container to PNG."},
        },
    )

    CONTAINER_KEY: str = "container_path"

    def label(self, lang: str = "en") -> str:
        return AlternativeFilesCatalogProcessState.HEIC_PNG_CONVERTED.label(lang)

    def description(self, lang: str = "en") -> str:
        return AlternativeFilesCatalogProcessState.HEIC_PNG_CONVERTED.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        container_path: Path = Path(RequiredParameter.of(context, self.CONTAINER_KEY))
        result: Dict[str, Any] = AlternativeFilesDataset(container_path, Path(str(context.root_path))).catalog(HEIC_TO_PNG)

        return {"resulting_state": AlternativeFilesCatalogProcessState.HEIC_PNG_CONVERTED, **result}
