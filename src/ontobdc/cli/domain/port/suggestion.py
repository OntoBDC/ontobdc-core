from abc import ABC, abstractmethod
from typing import List


class CommandSuggestionPort(ABC):
    """
    Port for finding the commands closest to what a user typed.
    """

    @abstractmethod
    def suggest(self, command_args: List[str]) -> List[str]:
        """
        Return the commands closest to the given arguments, best first.

        Empty when nothing is close enough to be worth showing: a wrong
        guess costs the reader more than no guess at all.
        """
        ...

    @property
    @abstractmethod
    def executable(self) -> str:
        """
        The name the executable is run as, which the hints point the reader to.
        """
        ...

    @abstractmethod
    def usage(self, command_args: List[str]) -> List[str]:
        """
        Return the forms the component named by the first argument answers to.

        The forms that have a flag the user typed come alone when there are
        any; otherwise the ones of the component come first, so a reader who
        got the flags wrong still sees what the component accepts. Empty when
        the first argument names no component.
        """
        ...
