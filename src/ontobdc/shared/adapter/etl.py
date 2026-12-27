"""Centralized ETL event and persisted-state contract helpers.

The OntoBDC ETL directory layout is shared across domain modules (storage,
context, container) and follows the canonical shape::

    <root_marker>/.__ontobdc__/etl/<module>/<phase>/<entity>/<state>.json

All contracts exposed by this module are encapsulated into
single-responsibility namespace classes, matching how
:mod:`ontobdc.shared.adapter.ontology` separates resource locators from
config adapters and :mod:`ontobdc.shared.adapter.config` keeps config
data and unset-container-root adapters in dedicated types.

No module-level constants are exposed; every consumer must import the
relevant class and access its :class:`ClassVar` attributes.  This keeps
refactors traceable (a typped attribute access fails with
``AttributeError`` at import time, not as a silent ``KeyError`` at
runtime) and the file listing small even when the contract grows.
"""

from typing import ClassVar


class EtlEventContextKeys:
    """Keys the shared ``CliContextPort`` carries between stages.

    A capability reads its input from the context using one of these
    names and/or writes its output back so the next capability in the
    pipeline can locate it without having to hardcode a string. Keeping
    the names in a class means typos become ``AttributeError`` at import
    time, not a silent ``None`` at runtime.
    """

    CONTAINER_PATH: ClassVar[str] = "container_path"


class EtlEventPayloadKeys:
    """Keys present inside the JSON payload a capability produces.

    Two capabilities or a capability + a renderer need to agree on these
    strings for a consumer to read a persisted event without importing
    the producer's private plugin package. Mapping every shared key here
    keeps the contract visible in one place.
    """

    SOURCE_PATH: ClassVar[str] = "source_path"
    RO_CRATE_HASH: ClassVar[str] = "ro-crate-hash"
    MIME: ClassVar[str] = "mime"
    METADATA: ClassVar[str] = "metadata"
    EVALUATION: ClassVar[str] = "evaluation"
    CONTENT_SIZE: ClassVar[str] = "contentSize"
    DATE_MODIFIED: ClassVar[str] = "dateModified"
    DATE_CREATED: ClassVar[str] = "dateCreated"


class EtlDirectoryContract:
    """Canonical filesystem fragment used by every persisted ETL event.

    Module/phase/entity fragments remain local to each domain's plugin
    package (``ETL_MODULE_NAME``, ``ETL_PHASE_NAME``, ``ETL_ENTITY_NAME``
    declared in ``storage.plugin.capability.transformation`` and the
    equivalent packages for ``context``, ``container``, …) because each
    domain owns its own fragment value. Only the directory name that
    lives directly under ``.__ontobdc__/`` is shared.
    """

    DIRECTORY_NAME: ClassVar[str] = "etl"
