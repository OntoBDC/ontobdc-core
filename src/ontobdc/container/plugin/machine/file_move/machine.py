from typing import Any, Dict, List, Optional, Type

from sismic.exceptions import CodeEvaluationError

from ontobdc.cli.adapter.logger import NullLogRepository
from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.cli.domain.port.logger import LogRepositoryPort
from ontobdc.cli.domain.response.command import CommandResponse
from ontobdc.container.adapter.file_move import FileMoveRequest
from ontobdc.container.plugin.machine.file_move.port import (
    FileMoveProcessStatePort,
    FileMoveStateTransitionHandlerPort,
)
from ontobdc.container.plugin.machine.file_move.state import FileMoveProcessState
from ontobdc.container.plugin.machine.file_move.statechart import FileMoveStatechart
from ontobdc.shared.adapter.capability import CapabilityExecutor
from ontobdc.shared.adapter.loader import CapabilityLoader
from ontobdc.shared.adapter.worker import StateWorkerAdapter
from ontobdc.shared.domain.port.capability import CapabilityPort


class FileMoveStateTransitionHandler(FileMoveStateTransitionHandlerPort):
    """
    Drive the statechart of the move of a file or folder of a container.

    Each transition resolves the capability of its target state by id and executes it. The move is not resumable: no
    state of it can be read back from disk, so a transition counts only if the capability of its target state has just
    run. A move that may not happen, or a step that fails, raises, and what the steps before it did is kept as it is.

    A system with more references to the path of a file than the container has hands it its own statechart, the states
    of it and the packages its capabilities are in.
    """

    def __init__(
        self,
        context: CliContextPort,
        logger: Optional[LogRepositoryPort] = None,
        statechart: Type[FileMoveStatechart] = FileMoveStatechart,
        states: Type[FileMoveProcessStatePort] = FileMoveProcessState,
        root_packages: Optional[List[str]] = None,
    ) -> None:
        self._context: CliContextPort = context
        self._logger: LogRepositoryPort = logger or NullLogRepository()
        self._statechart: Type[FileMoveStatechart] = statechart
        self._states: Type[FileMoveProcessStatePort] = states
        self._capability_loader: CapabilityLoader = (
            CapabilityLoader(root_packages=tuple(root_packages)) if root_packages else CapabilityLoader()
        )
        self._active_state: FileMoveProcessStatePort = states.UNDEFINED
        self._last_performed_state: Optional[FileMoveProcessStatePort] = None

    @property
    def current_state(self) -> FileMoveProcessStatePort:
        return self._active_state

    def can_transit_to(self, to_state: FileMoveProcessStatePort) -> bool:
        return self.current_state != to_state

    def perform_state_transition(self, to_state: FileMoveProcessStatePort) -> None:
        self._logger.log_info(f"File move transition: {self.current_state.value} -> {to_state.value}")
        capability_id: str = self._statechart.capability_id(to_state)
        capability_type: Any = self._capability_loader.get(capability_id)
        if capability_type is None:
            raise ValueError(f"File move capability not found: {capability_id}")

        capability: CapabilityPort = capability_type()
        CapabilityExecutor.execute(capability, self._context)
        self._last_performed_state = to_state

    def validate_state_transition(
        self,
        from_state: FileMoveProcessStatePort,
        to_state: FileMoveProcessStatePort,
    ) -> bool:
        return from_state != to_state and self._last_performed_state == to_state

    def bind_active_state(self, state: FileMoveProcessStatePort) -> None:
        self._active_state = state

    def execute(self) -> CommandResponse:
        worker: StateWorkerAdapter = StateWorkerAdapter(
            state_adapter=self._states,
            state_context_name=self._statechart.STATE_CONTEXT_NAME,
            handler=self,
            logger=self._logger,
            statechart_file_path=self._statechart.path(),
        )
        try:
            visited_states: List[str] = worker.work()
        except CodeEvaluationError as error:
            cause: Optional[BaseException] = error.__cause__
            if isinstance(cause, Exception):
                raise cause from None
            raise

        container: Any = FileMoveRequest.container(self._context)
        origin, destination_path = FileMoveRequest.paths(self._context)
        source: str = FileMoveRequest.relative(self._context, origin)
        target: str = FileMoveRequest.target(self._context)
        destination: str = FileMoveRequest.relative(self._context, destination_path)
        content: Dict[str, Any] = {
            "container": str(container),
            "from": source,
            "to": destination,
            "target": target,
            "current_state": self.current_state.value,
            "visited_states": visited_states,
        }
        self._logger.log_notice("The move finished successfully.")

        return CommandResponse(
            title="File Moved",
            description=f"{source} was moved to {destination}.",
            content=content,
        )
