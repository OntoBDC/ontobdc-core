from abc import ABC, abstractmethod
from typing import Dict, List


class CommandSuggestionPort(ABC):
    """
    Port for answering an invocation no command accepted: what is wrong with it, and what was probably meant.
    """

    @abstractmethod
    def problems(self, command_args: List[str]) -> List[str]:
        """
        Return what is wrong with the given arguments, one sentence for each thing: a flag that does not exist or
        that the command does not take, one that lacks its value, one that was not given.

        Empty when the shape of the invocation is not what is wrong.
        """
        ...

    @abstractmethod
    def examples(self, command_args: List[str]) -> List[Dict[str, str]]:
        """
        Return the examples declared for the component named by the first argument, each with its ``description`` and
        the ``command`` ready to be copied.
        """
        ...

    @abstractmethod
    def suggest(self, command_args: List[str]) -> List[str]:
        """
        Return the forms of the commands closest to the given arguments, best first.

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
