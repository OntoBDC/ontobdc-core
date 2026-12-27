"""Storage transformation capabilities — shared contract constants.

This module re-exports the shared ETL event contract from
:mod:`ontobdc.shared.adapter.etl` and extends it with the
canonical module/phase/entity fragment names used by storage
transformation capabilities that persist container-wide file metadata.
"""

from typing import ClassVar

from ontobdc.shared.adapter.etl import (
    EtlDirectoryContract,
    EtlEventContextKeys,
    EtlEventPayloadKeys,
)

ETL_MODULE_NAME: ClassVar[str] = "context"
ETL_PHASE_NAME: ClassVar[str] = "suggestion"
ETL_ENTITY_NAME: ClassVar[str] = "file"

ETL_DIRECTORY_NAME: ClassVar[str] = EtlDirectoryContract.DIRECTORY_NAME
CONTAINER_PATH_KEY: ClassVar[str] = EtlEventContextKeys.CONTAINER_PATH
SOURCE_PATH_RESULT_KEY: ClassVar[str] = EtlEventPayloadKeys.SOURCE_PATH
RO_CRATE_HASH_KEY: ClassVar[str] = EtlEventPayloadKeys.RO_CRATE_HASH
MIME_RESULT_KEY: ClassVar[str] = EtlEventPayloadKeys.MIME
METADATA_RESULT_KEY: ClassVar[str] = EtlEventPayloadKeys.METADATA
EVALUATION_RESULT_KEY: ClassVar[str] = EtlEventPayloadKeys.EVALUATION
CONTENT_SIZE_KEY: ClassVar[str] = EtlEventPayloadKeys.CONTENT_SIZE
DATE_MODIFIED_KEY: ClassVar[str] = EtlEventPayloadKeys.DATE_MODIFIED
DATE_CREATED_KEY: ClassVar[str] = EtlEventPayloadKeys.DATE_CREATED

__all__ = [
    "CONTAINER_PATH_KEY",
    "CONTENT_SIZE_KEY",
    "DATE_CREATED_KEY",
    "DATE_MODIFIED_KEY",
    "ETL_DIRECTORY_NAME",
    "ETL_ENTITY_NAME",
    "ETL_MODULE_NAME",
    "ETL_PHASE_NAME",
    "EtlDirectoryContract",
    "EtlEventContextKeys",
    "EtlEventPayloadKeys",
    "EVALUATION_RESULT_KEY",
    "METADATA_RESULT_KEY",
    "MIME_RESULT_KEY",
    "RO_CRATE_HASH_KEY",
    "SOURCE_PATH_RESULT_KEY",
]
