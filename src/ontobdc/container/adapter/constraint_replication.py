from pathlib import Path
from typing import Any, ClassVar, Dict, Optional

import yaml

from ontobdc.cli.adapter.init_config import InitContainerFiles


class ConstraintReplication:
    """
    What the application declares for its containers, replicated into the config of the container: the constraints
    and the packages whose machines the jobs of the container can execute.

    The application keeps them in its own config (the ``constraint`` mapping and the ``machine_packages`` list of the
    asset ``config.yaml``, put there from ``system.obdc``) and hands that config, as text, to the commands that
    refresh and check the container (``--config <body>``). The container keeps the copy it reads in its
    ``.__ontobdc__/config.yaml``, under the same keys. The copy is exact: what the container had under a key is
    replaced by what the body declares, and gone when the body declares none, so any change made to the copy in the
    container is discarded the next time it is replicated.

    A command given no body has nothing to replicate and nothing to compare: the container is left as it is.
    """

    KEY: ClassVar[str] = "constraint"
    PACKAGES_KEY: ClassVar[str] = "machine_packages"

    @classmethod
    def declared(cls, body: Optional[str]) -> Optional[Dict[str, Any]]:
        """
        What the body declares, by key: the constraints (a mapping) and the machine packages (a list of names),
        each empty when the body declares none, and ``None`` when there is no body at all.

        Raises:
            ValueError: the body is not a YAML (or JSON) mapping, declares its constraints as something other than
                a mapping, or its machine packages as something other than a list of names.
        """
        if body is None or not body.strip():
            return None

        try:
            loaded: Any = yaml.safe_load(body)
        except yaml.YAMLError as error:
            raise ValueError(f"The config body is not valid YAML: {error}") from error

        if loaded is None:
            return {cls.KEY: {}, cls.PACKAGES_KEY: []}

        if not isinstance(loaded, dict):
            raise ValueError("The config body must be a mapping.")

        constraints: Any = loaded.get(cls.KEY)
        if constraints is None:
            constraints = {}
        if not isinstance(constraints, dict):
            raise ValueError(f'The config body declares "{cls.KEY}" as something other than a mapping.')

        packages: Any = loaded.get(cls.PACKAGES_KEY)
        if packages is None:
            packages = []
        if not isinstance(packages, list) or not all(isinstance(name, str) and name.strip() for name in packages):
            raise ValueError(f'The config body declares "{cls.PACKAGES_KEY}" as something other than a list of package names.')

        return {cls.KEY: constraints, cls.PACKAGES_KEY: packages}

    @classmethod
    def in_container(cls, root_path: str) -> Dict[str, Any]:
        """What the config of the container holds of what the application declares; empty for what it holds none of."""
        config: Dict[str, Any] = InitContainerFiles.read_config(str(Path(root_path).expanduser().resolve()))
        constraints: Any = config.get(cls.KEY)
        packages: Any = config.get(cls.PACKAGES_KEY)

        return {
            cls.KEY: constraints if isinstance(constraints, dict) else {},
            cls.PACKAGES_KEY: packages if isinstance(packages, list) else [],
        }

    @classmethod
    def is_replicated(cls, root_path: str, body: Optional[str]) -> bool:
        """Whether the container holds what the body declares; true when there is no body to compare with."""
        declared: Optional[Dict[str, Any]] = cls.declared(body)
        if declared is None:
            return True

        return cls.in_container(root_path) == declared

    @classmethod
    def replicate(cls, root_path: str, body: Optional[str]) -> bool:
        """
        Put what the body declares in the config of the container. Returns whether the config was written;
        nothing is written when there is no body, or the container already holds the same.
        """
        declared: Optional[Dict[str, Any]] = cls.declared(body)
        if declared is None or cls.in_container(root_path) == declared:
            return False

        root: str = str(Path(root_path).expanduser().resolve())
        config: Dict[str, Any] = InitContainerFiles.read_config(root)
        key: str
        value: Any
        for key, value in declared.items():
            if value:
                config[key] = value
            else:
                config.pop(key, None)

        InitContainerFiles.write_config(root, config)
        return True
