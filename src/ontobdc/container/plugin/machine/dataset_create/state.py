from ontobdc.container.plugin.machine.dataset_create.port import (
    DatasetCreateProcessStatePort,
)


class DatasetCreateProcessState(DatasetCreateProcessStatePort):
    """
    Enum representing the possible states of the storage dataset creation process.
    """

    UNDEFINED = "__undefined__"
    INVALID_PATH = "__invalid_path__"
    DIRECTORY_READY = "__directory_ready__"
    DATASET_METADATA_READY = "__dataset_metadata_ready__"
    DATASET_CONTAINER_INDEX_READY = "__dataset_container_index_ready__"
    DATASET_FACADE_VALID = "__dataset_facade_valid__"

    def label(self, lang: str = "en") -> str:
        labels = {
            "en": {
                self.UNDEFINED: "Undefined",
                self.INVALID_PATH: "Invalid Path",
                self.DIRECTORY_READY: "Directory Ready",
                self.DATASET_METADATA_READY: "Dataset Metadata Ready",
                self.DATASET_CONTAINER_INDEX_READY: "Dataset Container Index Ready",
                self.DATASET_FACADE_VALID: "Dataset Facade Valid",
            },
            "pt-br": {
                self.UNDEFINED: "Indefinido",
                self.INVALID_PATH: "Caminho Invalido",
                self.DIRECTORY_READY: "Diretorio Pronto",
                self.DATASET_METADATA_READY: "Metadados do Dataset Prontos",
                self.DATASET_CONTAINER_INDEX_READY: "Indice do Dataset no Container Pronto",
                self.DATASET_FACADE_VALID: "Facade do Dataset Valida",
            },
        }
        return labels.get(lang, labels["en"]).get(self, self.value)

    def description(self, lang: str = "en") -> str:
        descriptions = {
            "en": {
                self.UNDEFINED: "Initial state before the target dataset directory exists.",
                self.INVALID_PATH: "The target path points to an existing file and cannot be used as a dataset directory.",
                self.DIRECTORY_READY: "The target dataset directory exists and is ready for the next creation steps.",
                self.DATASET_METADATA_READY: "The dataset metadata file exists and contains a valid dataset description.",
                self.DATASET_CONTAINER_INDEX_READY: "The container metadata file contains the dataset entry and remains synchronized with the dataset metadata file.",
                self.DATASET_FACADE_VALID: "The dataset has its facade and the facade conforms to the shapes.",
            },
            "pt-br": {
                self.UNDEFINED: "Estado inicial antes da existencia do diretorio alvo do dataset.",
                self.INVALID_PATH: "O caminho alvo aponta para um arquivo existente e nao pode ser usado como diretorio de dataset.",
                self.DIRECTORY_READY: "O diretorio alvo do dataset existe e esta pronto para as proximas etapas da criacao.",
                self.DATASET_METADATA_READY: "O arquivo de metadados do dataset existe e contem uma descricao valida do dataset.",
                self.DATASET_CONTAINER_INDEX_READY: "O container.ttl contem a entrada do dataset e esta sincronizado com o dataset.ttl.",
                self.DATASET_FACADE_VALID: "O dataset tem a sua facade e a facade atende as shapes.",
            },
        }
        return descriptions.get(lang, descriptions["en"]).get(self, "")

    @staticmethod
    def get_state(state: str) -> "DatasetCreateProcessState":
        return getattr(DatasetCreateProcessState, state.upper())
