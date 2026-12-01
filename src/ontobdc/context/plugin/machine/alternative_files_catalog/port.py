from abc import abstractmethod
from enum import Enum

from ontobdc.cli.domain.port.handler import StateTransitionHandlerPort


class AlternativeFilesCatalogProcessStatePort(str, Enum):
    """
    Base enum contract for the states of the cataloging of the alternative files of a container.
    """


class AlternativeFilesCatalogStateTransitionHandlerPort(StateTransitionHandlerPort):
    @property
    @abstractmethod
    def current_state(self) -> AlternativeFilesCatalogProcessStatePort:
        ...

    @property
    @abstractmethod
    def observed_state(self) -> AlternativeFilesCatalogProcessStatePort:
        ...

    @abstractmethod
    def can_transit_to(self, to_state: AlternativeFilesCatalogProcessStatePort) -> bool:
        ...

    @abstractmethod
    def perform_state_transition(self, to_state: AlternativeFilesCatalogProcessStatePort) -> None:
        ...

    @abstractmethod
    def validate_state_transition(
        self,
        from_state: AlternativeFilesCatalogProcessStatePort,
        to_state: AlternativeFilesCatalogProcessStatePort,
    ) -> bool:
        ...

    @abstractmethod
    def bind_active_state(self, state: AlternativeFilesCatalogProcessStatePort) -> None:
        ...
