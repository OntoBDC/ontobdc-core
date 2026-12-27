from typing import Any, Dict

from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.adapter.capability import TransactionCapability
from ontobdc.shared.domain.model.capability import CapabilityMetadata
from ontobdc.container.plugin.machine.dataset_create.state import DatasetCreateProcessState
from ontobdc.container.plugin.check.is_dataset_facade_valid.check import (
    problem as facade_problem,
)
from ontobdc.container.plugin.check.is_dataset_facade_valid.hotfix import (
    main as hotfix_dataset_facade_valid,
)


class DatasetFacadeValidCapability(TransactionCapability):
    METADATA = CapabilityMetadata(
        id="org.ontobdc.container.plugin.capability.transformation.target.dataset_facade_valid",
        version="1.0.0",
        name="Dataset Facade Valid",
        description="Ensure that the target storage dataset has a facade that conforms to the shapes.",
        author=["http://kb.elias.eng.br/nid/elias.ttl#Elias"],
        tags=["storage", "dataset", "create", "facade"],
        supported_languages=["en", "pt-br"],
        log_message={
            "info": {"en": "The dataset has a valid facade."},
            "debug_entry": {"en": "Writing the facade of the dataset."},
        },
    )

    def label(self, lang: str = "en") -> str:
        return DatasetCreateProcessState.DATASET_FACADE_VALID.label(lang)

    def description(self, lang: str = "en") -> str:
        return DatasetCreateProcessState.DATASET_FACADE_VALID.description(lang)

    def execute(self, context: CliContextPort) -> Dict[str, Any]:
        target_path: str = str(context.get_parameter_value("dataset_path")).strip()
        root_path: str = str(context.root_path).strip()
        if hotfix_dataset_facade_valid(dataset_path=target_path, root_path=root_path) != 0:
            raise ValueError(f"The facade of the dataset could not be written: {facade_problem(target_path)}")

        return {
            "resulting_state": DatasetCreateProcessState.DATASET_FACADE_VALID,
            "path": target_path,
        }
