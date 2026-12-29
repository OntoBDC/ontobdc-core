from difflib import get_close_matches
from dataclasses import dataclass, field
from typing import Any, ClassVar, Dict, List, Optional, Tuple


@dataclass
class CommandMatch:
    """
    How the arguments a user typed fit one command of the catalog.
    """

    entry: Dict[str, Any]
    given: List[Dict[str, Any]] = field(default_factory=list)
    refused: List[str] = field(default_factory=list)
    without_value: List[Dict[str, Any]] = field(default_factory=list)
    unexpected: List[str] = field(default_factory=list)

    @property
    def missing(self) -> List[Dict[str, Any]]:
        """The arguments the command does not declare as optional and that were not typed."""
        return [
            argument for argument in self.entry["arguments"]
            if argument not in self.given and not argument["optional"]
        ]

    @property
    def rank(self) -> Tuple[int, int, int]:
        """The lower, the closer the command is to what was typed: most flags in common first, then fewest missing."""
        return (-len(self.given), len(self.missing), len(self.without_value) + len(self.unexpected))


class CommandArgumentDiagnosis:
    """
    Says what is wrong with an invocation no command accepted, and which command it was meant to be.

    It reads the catalog of the commands, the one the help is drawn from, so it names only flags that exist. The
    command that was meant is the one that has most of the flags typed and lacks fewest of its own: someone who
    typed ``--create`` with a flag it does not take is answered about ``--create``, and not about another command.
    """

    #: The module whose commands are typed right after the program, such as ``ontobdc init``.
    ROOT_MODULE: ClassVar[str] = "cli"
    SUGGESTION_LIMIT: ClassVar[int] = 3
    FLAG_SIMILARITY: ClassVar[float] = 0.75
    COMMAND_SIMILARITY: ClassVar[float] = 0.6

    def __init__(self, executable: str, catalog: List[Dict[str, Any]], command_args: List[str]) -> None:
        self._executable: str = executable
        self._catalog: List[Dict[str, Any]] = catalog
        self._module: Optional[str] = self._module_of(command_args)
        self._typed: List[str] = (
            command_args[1:] if command_args and command_args[0] == self._module else list(command_args)
        )
        self._command: str = command_args[0] if command_args else ""
        self._entries: List[Dict[str, Any]] = [entry for entry in catalog if entry["module"] == self._module]
        self._flags: List[str] = [
            word for entry in self._entries for argument in entry["arguments"] for word in argument["accepts"]
        ]

    @property
    def module(self) -> Optional[str]:
        """The module the invocation names, or None when it names one that does not exist."""
        return self._module

    def problems(self) -> List[str]:
        """
        Return what is wrong with the arguments, one sentence for each thing, in the order they were typed.

        Empty when nothing was typed after the command, when what is wrong is not the shape of the invocation, and for
        a module that hands its arguments to another program, whose flags are not in the catalog.
        """
        if self._module is None:
            return [self._unknown_command()]
        if self._is_delegated() or not self._typed:
            return []

        match: CommandMatch = self._closest(self._typed)
        name: str = self._name_of(self._module)
        problems: List[str] = []
        for flag in match.refused:
            if flag not in self._flags:
                similar: List[str] = self._similar_flags(flag)
                hint: str = f" Did you mean `{similar[0]}`?" if similar else ""
                problems.append(f"`{flag}` does not exist in `{name}`.{hint}")
            else:
                problems.append(
                    f"`{flag}` is not accepted by `{self.form(match.entry)}`: {match.entry['description']}"
                )
        for argument in match.without_value:
            problems.append(f"`{argument['accepts'][0]}` needs a value: {self._form_of_given(match)}")
        for value in match.unexpected:
            problems.append(f"`{value}` is not expected there. A value with spaces goes between quotes.")
        if not problems and match.given and match.missing:
            missing: str = ", ".join(f"`{argument['accepts'][0]}`" for argument in match.missing)
            problems.append(f"The command is `{self.form(match.entry)}`, and this was not given: {missing}.")

        return problems

    def suggestions(self) -> List[str]:
        """
        Return the forms of the commands the invocation was meant to be, the closest first.

        Empty when the shape is the one of a command: it was the right one and failed on something else, such as a
        value.
        """
        if self._module is None:
            return [f"{self._executable} {name}" for name in self._similar_commands()]
        if self._is_delegated():
            return []

        corrected: List[str] = [
            (self._similar_flags(word) or [word])[0] if word.startswith("-") and word not in self._flags else word
            for word in self._typed
        ]
        if corrected == self._typed and self._is_a_shape(self._closest(self._typed)):
            return []

        matches: List[CommandMatch] = [match for match in self._matches(corrected) if match.given]
        if not matches:
            return [f"{self._name_of(self._module)} --help"]

        closest: Tuple[int, int] = matches[0].rank[:2]
        return [self.form(match.entry) for match in matches if match.rank[:2] == closest][:self.SUGGESTION_LIMIT]

    def usage(self) -> List[str]:
        """
        Return the forms of the module, those that have a flag that was typed alone when there are any.
        """
        with_typed_flag: List[Dict[str, Any]] = [
            entry for entry in self._entries
            if any(word in argument["accepts"] for argument in entry["arguments"] for word in self._typed)
        ]
        return [self.form(entry) for entry in with_typed_flag or self._entries]

    def examples(self) -> List[Dict[str, str]]:
        """
        Return the examples the commands of the module declare, or the ones of the program for a command that does not
        exist.
        """
        module: str = self._module if self._module is not None else self.ROOT_MODULE
        return [example for entry in self._catalog if entry["module"] == module for example in entry["examples"]]

    def form(self, entry: Dict[str, Any]) -> str:
        """The command as it is typed, with ``<value>`` where a value goes and what is optional between brackets."""
        parts: List[str] = [
            f"[{self._argument_form(argument)}]" if argument["optional"] else self._argument_form(argument)
            for argument in entry["arguments"]
        ]
        return " ".join([self._name_of(entry["module"])] + parts)

    def _form_of_given(self, match: CommandMatch) -> str:
        """The command with only the arguments that were typed, in the order it declares them."""
        parts: List[str] = [
            self._argument_form(argument) for argument in match.entry["arguments"] if argument in match.given
        ]
        return " ".join([self._name_of(match.entry["module"])] + parts)

    @staticmethod
    def _argument_form(argument: Dict[str, Any]) -> str:
        if not argument["valued"]:
            return argument["accepts"][0]

        return f"{argument['accepts'][0]} {'[<value>]' if argument['value_optional'] else '<value>'}"

    def _name_of(self, module: str) -> str:
        return self._executable if module == self.ROOT_MODULE else f"{self._executable} {module}"

    def _module_of(self, command_args: List[str]) -> Optional[str]:
        if not command_args or command_args[0].startswith("-"):
            return self.ROOT_MODULE

        first: str = command_args[0]
        if any(entry["module"] == first for entry in self._catalog):
            return first
        if first in self._root_words():
            return self.ROOT_MODULE

        return None

    def _root_words(self) -> List[str]:
        return [
            word for entry in self._catalog if entry["module"] == self.ROOT_MODULE
            for argument in entry["arguments"] for word in argument["accepts"] if not word.startswith("-")
        ]

    def _is_delegated(self) -> bool:
        """Whether the module only hands over what is typed: its command declares the module itself as the argument."""
        return self._module in self._flags

    def _unknown_command(self) -> str:
        modules: List[str] = sorted({entry["module"] for entry in self._catalog} | set(self._root_words()))
        return f"`{self._command}` is not a command of {self._executable}. The commands are: {', '.join(modules)}."

    def _similar_commands(self) -> List[str]:
        modules: List[str] = sorted({entry["module"] for entry in self._catalog} | set(self._root_words()))
        return get_close_matches(self._command, modules, self.SUGGESTION_LIMIT, self.COMMAND_SIMILARITY)

    def _similar_flags(self, flag: str) -> List[str]:
        return get_close_matches(flag, self._flags, 1, self.FLAG_SIMILARITY)

    @staticmethod
    def _is_a_shape(match: CommandMatch) -> bool:
        return bool(match.given) and not match.refused and not match.missing

    def _closest(self, typed: List[str]) -> CommandMatch:
        return self._matches(typed)[0]

    def _matches(self, typed: List[str]) -> List[CommandMatch]:
        """How what was typed fits each command of the module, the closest first."""
        return sorted((self._match(entry, typed) for entry in self._entries), key=lambda match: match.rank)

    @staticmethod
    def _match(entry: Dict[str, Any], typed: List[str]) -> CommandMatch:
        match: CommandMatch = CommandMatch(entry=entry)
        position: int = 0
        while position < len(typed):
            word: str = typed[position]
            position += 1
            argument: Optional[Dict[str, Any]] = next(
                (candidate for candidate in entry["arguments"] if word in candidate["accepts"]), None
            )
            has_value: bool = position < len(typed) and not typed[position].startswith("--")
            if argument is None:
                if not word.startswith("-"):
                    match.unexpected.append(word)
                    continue
                match.refused.append(word)
                # The value of a flag the command refuses is refused with it.
                position += 1 if has_value else 0
                continue

            if argument not in match.given:
                match.given.append(argument)
            if not argument["valued"]:
                continue
            if has_value and typed[position].strip():
                position += 1
                continue
            if not argument["value_optional"]:
                match.without_value.append(argument)
            position += 1 if has_value else 0

        return match
