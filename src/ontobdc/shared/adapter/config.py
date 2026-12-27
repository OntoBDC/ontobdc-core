import os
from typing import Any, Dict, List, Optional
from pathlib import Path
import subprocess
from importlib.util import find_spec
from importlib.metadata import distributions

import yaml

from ontobdc.shared.domain.port.config import ConfigDataPort
from ontobdc.shared.domain.model.language import LanguageResource
from ontobdc.shared.domain.exception.config import (
    ContainerRootDirectoryNotSetError,
)


class ConfigDataAdapter(ConfigDataPort):
    """
    Adapter for retrieving and managing configuration data for the OntoBDC application.
    It reads settings from the `.__ontobdc__/config.yaml` file located in the container root.
    """
    def __init__(self, root_dir: str = None):
        self._root_dir: str = root_dir
        if not isinstance(self._root_dir, str):
            try:
                self._root_dir = self._get_root_dir()
            except ContainerRootDirectoryNotSetError as e:
                raise e

        self._config_dir: str = os.path.join(self._root_dir, ".__ontobdc__")
        self._config_file: str = os.path.join(self._config_dir, "config.yaml")

        self._script_dir: str = self._get_script_dir()
        self._config_data: Dict[str, Any] = self._get_config_data()
        self._context_data: Dict[str, Any] = (self._config_data or {}).get("context", {})

    @property
    def path(self) -> Path:
        """
        Gets the absolute path to the container's config.yaml file.
        """
        return Path(self._config_file)

    @property
    def all(self) -> Optional[Dict[str, Any]]:
        """
        Get all config data.
        """
        if not self._config_data:
            self._config_data = self._get_config_data()

        return self._config_data

    @property
    def root_dir(self) -> Path:
        """
        Gets the absolute path to the container's root directory.
        """
        return Path(self._root_dir)

    @property
    def script_dir(self) -> Path:
        """
        Gets the absolute path to the OntoBDC package directory.
        """
        return Path(self._script_dir)

    @property
    def config_dir(self) -> Path:
        """
        Gets the absolute path to the configuration directory (.__ontobdc__).
        """
        return Path(self._config_dir)

    @property
    def config_file(self) -> Path:
        """
        Gets the absolute path to the config.yaml file.
        """
        return Path(self._config_file)

    @property
    def available_languages(self) -> List[LanguageResource]:
        """
        Get available languages.
        """
        languages: List[LanguageResource] = []

        for distribution in distributions():
            package_name = distribution.metadata.get("Name", "").strip()
            if not package_name or "_core_" not in package_name:
                continue

            language_id = package_name.split("_core_", 1)[0]
            description = None

            languages.append(
                LanguageResource(
                    id=language_id,
                    name=package_name,
                    description=description,
                )
            )

        languages.sort(key=lambda resource: resource.name)
        return languages

    @property
    def default_language(self) -> Optional[str]:
        """
        Get default language.
        """
        lang: str = self.context_data.get("obdc", {}).get("contextLanguage", None)

        if lang in [lang.id for lang in self.available_languages]:
            return lang

        return None

    @property
    def machine_packages(self) -> List[str]:
        """
        The installed Python packages, besides ``ontobdc``, whose machines the jobs of the container can execute
        (``machine_packages`` of the config.yaml of the container, a list of package names, such as ``infobim``).
        A container that names none has none.

        Raises:
            ValueError: ``machine_packages`` is not a list of names.
        """
        packages: Any = (self._config_data or {}).get("machine_packages", [])
        if not isinstance(packages, list) or not all(isinstance(name, str) and name.strip() for name in packages):
            raise ValueError(f"machine_packages of {self._config_file} must be a list of package names.")

        return [name.strip() for name in packages]

    @property
    def context_data(self) -> Dict[str, Any]:
        """
        Get context data.
        """
        return self._context_data

    @staticmethod
    def is_a3_installed() -> bool:
        """
        Return True when the optional ``ontobdc-a3`` natural-language
        reasoning package (import name ``ontobdc_a3``) is importable.

        ``ontobdc-a3`` carries the spaCy stack, so features that need
        lemmatization, tokenization or intent parsing must guard on this
        before importing anything from ``ontobdc_a3``.
        """
        try:
            return find_spec("ontobdc_a3") is not None
        except (AttributeError, ImportError, ValueError):
            return False

    def get_config_file(self, config_dir: str = None) -> str:
        """
        Get the configuration file path (config.yaml) inside the configuration directory.
        """
        if not config_dir or not os.path.exists(config_dir):
            config_dir = self._config_dir

        return os.path.join(config_dir, "config.yaml")

    @classmethod
    def find_container_root(cls, current_dir: Path) -> Optional[Path]:
        """
        Recursively search for the container root, stopping safely at any
        filesystem root, by looking for ``.__ontobdc__/config.yaml``.
        """
        config_file: Path = current_dir / ".__ontobdc__" / "config.yaml"
        if config_file.is_file():
            return current_dir

        parent_dir: Path = current_dir.parent
        if parent_dir == current_dir:
            return None

        return cls.find_container_root(parent_dir)

    def _get_root_dir(self) -> str:
        """
        Get the directory where the container root is stored.

        Returns:
            The path to the container root directory
        """
        root: Optional[str] = self.current_root()
        if root is None:
            raise ContainerRootDirectoryNotSetError("Container root directory not set.")
        return root

    @classmethod
    def current_root(cls) -> Optional[str]:
        """
        The container root the process works in: the one ``ONTOBDC_CONTAINER_ROOT`` names, else the one around the
        working directory; None when it works in no container.
        """
        container_root: Optional[str] = os.environ.get("ONTOBDC_CONTAINER_ROOT")
        if container_root and os.path.exists(container_root):
            return container_root

        discovered_root: Optional[Path] = cls.find_container_root(
            Path.cwd().expanduser().resolve()
        )
        if discovered_root is not None and discovered_root.exists():
            return str(discovered_root)

        return None

    def _get_script_dir(self) -> str:
        return ConfigDataAdapter.get_script_dir()

    @staticmethod
    def get_script_dir() -> str:
        """
        Get the module root directory (ontobdc/).
        
        Tries multiple strategies:
        1. Uses the installed package path
        2. Uses pip show to find the location
        3. Falls back to the current file's directory
        """
        try:
            import ontobdc
            if hasattr(ontobdc, '__path__'):
                package_path: str
                for package_path in list(ontobdc.__path__):
                    candidate_path: Path = Path(package_path).expanduser().resolve()
                    if all((candidate_path / directory_name).is_dir() for directory_name in ["cli", "shared"]):
                        return str(candidate_path)

                package_path = list(ontobdc.__path__)[0]
                return str(Path(package_path).expanduser().resolve())
        except Exception:
            pass

        try:
            # pip show ontobdc | grep Location
            location = subprocess.check_output(["pip", "show", "ontobdc", "|", "grep", "Location"]).decode("utf-8").split(":")[1].strip()
            if location:
                return os.path.join(location, "ontobdc")
        except Exception:
            pass

        script_dir = os.path.dirname(os.path.abspath(__file__))
        module_root = os.path.abspath(os.path.join(script_dir, ".."))

        return module_root

    def _get_config_data(self) -> Optional[Dict[str, Any]]:
        """
        Load and validate the container configuration from .__ontobdc__/config.yaml.
        
        Returns:
            The validated configuration dictionary, or None if invalid or missing.
        """
        config_file: str = self.get_config_file()

        if not os.path.isfile(config_file):
            return None

        try:
            with open(config_file, "r") as f:
                cfg = yaml.safe_load(f) or {}
                directory = cfg.get("directory")
                if not isinstance(directory, dict):
                    directory = {}
                    cfg["directory"] = directory

                root = directory.get("root")
                if not isinstance(root, dict):
                    root = {}
                    directory["root"] = root

                if not root.get("absolute_path"):
                    root["absolute_path"] = self._root_dir

                return cfg
        except Exception:
            return None


class UnsetContainerRootConfigDataAdapter(ConfigDataAdapter):
    """
    Adapter for contexts where the container root directory
    is intentionally unavailable.
    """
    def __init__(self):
        self._root_dir: Optional[str] = None
        self._config_dir: Optional[str] = None
        self._config_file: Optional[str] = None
        self._config_data: Optional[Dict[str, Any]] = None
        self._context_data: Dict[str, Any] = {}
        self._script_dir: str = self._get_script_dir()

    @property
    def path(self) -> Path:
        """
        Gets the absolute path to the config.yaml file.
        """
        self._raise_container_root_not_set()

    @property
    def all(self) -> Optional[Dict[str, Any]]:
        """
        Get all config data.
        """
        self._raise_container_root_not_set()

    @property
    def root_dir(self) -> Path:
        """
        Gets the absolute path to the container's root directory.
        """
        self._raise_container_root_not_set()

    @property
    def config_dir(self) -> Path:
        """
        Gets the absolute path to the configuration directory (.__ontobdc__).
        """
        self._raise_container_root_not_set()

    @property
    def config_file(self) -> Path:
        """
        Gets the absolute path to the config.yaml file.
        """
        self._raise_container_root_not_set()

    def get_config_file(self, config_dir: str = None) -> str:
        """
        Get the configuration file path (config.yaml) inside the configuration directory.
        """
        self._raise_container_root_not_set()

    def find_container_root(self, current_dir: Path) -> Optional[Path]:
        """
        Recursively search for container root by looking for .__ontobdc__/config.yaml.
        """
        self._raise_container_root_not_set()

    def _raise_container_root_not_set(self) -> None:
        raise ContainerRootDirectoryNotSetError()
