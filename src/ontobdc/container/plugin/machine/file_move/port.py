from abc import ABC, abstractmethod
from enum import Enum

from ontobdc.cli.domain.port.handler import StateTransitionHandlerPort


class FileMoveProcessStatePort(str, Enum):
    """
    Base enum contract for the states of the move of a file or folder of a container.
    """


class FileMoveStateTransitionHandlerPort(StateTransitionHandlerPort):
    @property
    @abstractmethod
    def current_state(self) -> FileMoveProcessStatePort:
        ...

    @abstractmethod
    def can_transit_to(self, to_state: FileMoveProcessStatePort) -> bool:
        ...

    @abstractmethod
    def perform_state_transition(self, to_state: FileMoveProcessStatePort) -> None:
        ...

    @abstractmethod
    def validate_state_transition(
        self,
        from_state: FileMoveProcessStatePort,
        to_state: FileMoveProcessStatePort,
    ) -> bool:
        ...

    @abstractmethod
    def bind_active_state(self, state: FileMoveProcessStatePort) -> None:
        ...
