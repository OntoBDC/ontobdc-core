from pathlib import Path
from typing import Any, Dict, List, Optional

from sismic.exceptions import CodeEvaluationError

from ontobdc.cli.adapter.logger import NullLogRepository
from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.cli.domain.port.logger import LogRepositoryPort
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.shared.adapter.capability import CapabilityExecutor
from ontobdc.shared.adapter.parameter import RequiredParameter
from ontobdc.shared.adapter.loader import CapabilityLoader
from ontobdc.shared.adapter.worker import StateWorkerAdapter
from ontobdc.shared.domain.port.capability import CapabilityPort

from ontobdc.context.plugin.machine.alternative_files_catalog.etl import AlternativeFilesCatalogEtlEvent
from ontobdc.context.plugin.machine.alternative_files_catalog.port import (
    AlternativeFilesCatalogProcessStatePort,
    AlternativeFilesCatalogStateTransitionHandlerPort,
)
from ontobdc.context.plugin.machine.alternative_files_catalog.state import AlternativeFilesCatalogProcessState
from ontobdc.context.plugin.machine.alternative_files_catalog.statechart import AlternativeFilesCatalogStatechart


def _load_state_capability(
    loader: CapabilityLoader,
    state: AlternativeFilesCatalogProcessStatePort,
) -> CapabilityPort:
    capability_id: str = AlternativeFilesCatalogStatechart.capability_id(state)
    capability_type: Any = loader.get(capability_id)
    if capability_type is None:
        raise ValueError(f"Alternative files catalog capability not found: {capability_id}")

    return capability_type()


class AlternativeFilesCatalogStateTransitionHandler(AlternativeFilesCatalogStateTransitionHandlerPort):
    """
    Drive the statechart that catalogs the alternative files of a container.

    There is a state for each conversion, in the order of the statechart, and nothing cheap on disk says one was reached: the
    copies are there or not as the files are. So the machine always performs each, and counts it only if it has just been
    performed.
    """

    STATE_CONTEXT_NAME: str = "AlternativeFilesCatalogProcessStatePort"

    def __init__(
        self,
        context: CliContextPort,
        logger: Optional[LogRepositoryPort] = None,
    ) -> None:
        self._context: CliContextPort = context
        self._logger: LogRepositoryPort = logger or NullLogRepository()
        self._capability_loader: CapabilityLoader = CapabilityLoader()
        self._active_state: Optional[AlternativeFilesCatalogProcessStatePort] = None
        self._last_performed_state: Optional[AlternativeFilesCatalogProcessStatePort] = None
        # What each conversion did, by the name of its state.
        self._results: Dict[str, Dict[str, Any]] = {}

    @property
    def current_state(self) -> AlternativeFilesCatalogProcessStatePort:
        if self._active_state is not None:
            return self._active_state

        return self.observed_state

    @property
    def observed_state(self) -> AlternativeFilesCatalogProcessStatePort:
        """
        The state the machine reached. Nothing on disk tells the cataloging is done, so it starts from
        the initial state, and after that it is the state that was just performed.
        """
        if self._last_performed_state is not None:
            return self._last_performed_state

        return AlternativeFilesCatalogProcessState.UNDEFINED

    def can_transit_to(self, to_state: AlternativeFilesCatalogProcessStatePort) -> bool:
        return self.current_state != to_state

    def perform_state_transition(self, to_state: AlternativeFilesCatalogProcessStatePort) -> None:
        self._logger.log_info(
            f"Alternative files catalog transition: {self.current_state.value} -> {to_state.value}",
        )
        capability: CapabilityPort = _load_state_capability(self._capability_loader, to_state)
        result: Dict[str, Any] = CapabilityExecutor.execute(capability, self._context)
        self._results[to_state.value.strip("_")] = {key: value for key, value in result.items() if key != "resulting_state"}
        AlternativeFilesCatalogEtlEvent.write(
            Path(RequiredParameter.of(self._context, "container_path")).expanduser().resolve(),
            str(RequiredParameter.of(self._context, "procedure_iri")),
            to_state,
            result,
        )
        self._last_performed_state = to_state

    def validate_state_transition(
        self,
        from_state: AlternativeFilesCatalogProcessStatePort,
        to_state: AlternativeFilesCatalogProcessStatePort,
    ) -> bool:
        if from_state == to_state:
            return False

        return self._last_performed_state == to_state

    def bind_active_state(self, state: AlternativeFilesCatalogProcessStatePort) -> None:
        self._active_state = state

    def execute(self) -> CommandResponse:
        worker: StateWorkerAdapter = StateWorkerAdapter(
            state_adapter=AlternativeFilesCatalogProcessState,
            state_context_name=self.STATE_CONTEXT_NAME,
            handler=self,
            logger=self._logger,
            statechart_file_path=AlternativeFilesCatalogStatechart.path(),
        )
        try:
            visited_states: List[str] = worker.work()
        except CodeEvaluationError as error:
            cause: Optional[BaseException] = error.__cause__
            if isinstance(cause, Exception):
                raise cause from None
            raise

        content: Dict[str, Any] = {
            "conversions": self._results,
            "current_state": self.current_state.value,
            "visited_states": visited_states,
        }
        self._logger.log_notice("The alternative files of the container were cataloged.")

        return CommandResponse(
            title="Alternative Files Cataloged",
            description="The converted copies of the files of the container are in its dataset of alternative files, and described.",
            content=content,
        )
