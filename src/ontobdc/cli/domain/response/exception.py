from typing import Any, Dict, List, Optional

from ontobdc.cli.domain.port.suggestion import CommandSuggestionPort
from ontobdc.cli.domain.response.command import ExceptionCommandResponse
from ontobdc.cli.domain.exception.command import CliCommandArgumentException


class ExceptionResponseBuilder:
    """
    Turn a failure with no builder of its own into a response.

    Every uncaught failure reaches the user through the same response
    model, so a type nobody registered a builder for still gets rendered
    rather than crashing the error path itself.

    Beyond the message, the response names the kind of failure and says how
    to find out what the executable accepts, so a reader who cannot see the
    source (an assistant driving the CLI, for one) is not left with an
    exception message and nowhere to go. A value that was never set, which
    Python reports as an attribute of ``None``, is said as what it is: an
    input the command needed and did not get.
    """

    NONE_ATTRIBUTE_MARKER: str = "'NoneType' object has no attribute"

    def __init__(
        self,
        exception: Exception,
        suggestion: CommandSuggestionPort,
    ) -> None:
        self._exception: Exception = exception
        self._suggestion: CommandSuggestionPort = suggestion

    def build(self) -> ExceptionCommandResponse:
        description: str = f"Command execution failed as <{type(self._exception).__name__}>."
        content: Dict[str, Any] = {
            "error": str(self._exception),
            "exception": type(self._exception).__name__,
        }
        if self.NONE_ATTRIBUTE_MARKER in str(self._exception):
            content["cause"] = (
                "A value the command needs was not set: a flag, an environment variable, "
                "or a container that was not initialized."
            )
        content["next_steps"] = self._next_steps()

        return ExceptionCommandResponse(description=description, content=content)

    def _next_steps(self) -> List[str]:
        executable: str = self._suggestion.executable

        return [
            f"List the commands: {executable} --help",
            f"List the forms of one command: {executable} <command> --help",
            f"Initialize the current folder as a container, when it is not one: {executable} init",
        ]


class FileNotFoundErrorResponseBuilder(ExceptionResponseBuilder):
    """
    Say which file a command could not find.

    A command reads the configuration of the container from the folder it
    runs in, so a missing file is most often a folder that was never
    initialized. The builder names the file and the folder, and the command
    that initializes it.
    """

    def build(self) -> ExceptionCommandResponse:
        missing: Any = getattr(self._exception, "filename", None) or str(self._exception)
        executable: str = self._suggestion.executable

        return ExceptionCommandResponse(
            description=f"Command execution failed as <{type(self._exception).__name__}>.",
            content={
                "error": f"The file {missing} does not exist.",
                "exception": type(self._exception).__name__,
                "cause": (
                    "The command reads it from the folder it runs in, which is probably not an initialized container."
                ),
                "next_steps": [
                    f"Initialize the current folder: {executable} init",
                    f"Or run the command from the folder of an initialized container.",
                    f"List the commands: {executable} --help",
                ],
            },
        )


class RequiredParameterMissingErrorResponseBuilder(ExceptionResponseBuilder):
    """
    Say which parameter a command needed and how it gets one.

    A parameter comes from a flag of the command or, for the ones that name
    the container, from the folder the command runs in; so the answer is
    the flag form and the initialization of the folder.
    """

    def build(self) -> ExceptionCommandResponse:
        executable: str = self._suggestion.executable
        parameter: str = getattr(self._exception, "parameter")
        flag: str = "--" + parameter.replace("_", "-")

        return ExceptionCommandResponse(
            description=f"Command execution failed as <{type(self._exception).__name__}>.",
            content={
                "error": str(self._exception),
                "parameter": parameter,
                "exception": type(self._exception).__name__,
                "next_steps": [
                    f"Give it as a flag, if the command has one: {flag} <value>",
                    f"Or run it in the folder of an initialized container ({executable} init initializes the current folder).",
                    f"List the forms of the command: {executable} <command> --help",
                ],
            },
        )


class CliCommandArgumentExceptionResponseBuilder:
    """
    Turn a rejected invocation into the response the user reads.

    Beyond naming the failure, the builder asks the suggestion port what is
    wrong with what was typed, which registered commands come closest to it
    and the examples of that component, so the reader can correct the
    invocation instead of guessing another. Nothing of it is said when the
    exception carries no arguments: a command that refused a *value* was
    itself the right command.
    """

    PROBLEMS_KEY: str = "problems"
    SUGGESTION_KEY: str = "did you mean"
    EXAMPLES_KEY: str = "examples"
    USAGE_KEY: str = "usage"
    UNSET_FLAGS_KEY: str = "flags_not_set"
    NEXT_STEPS_KEY: str = "next_steps"

    def __init__(
        self,
        exception: CliCommandArgumentException,
        suggestion: CommandSuggestionPort,
    ) -> None:
        self._exception: CliCommandArgumentException = exception
        self._suggestion: CommandSuggestionPort = suggestion

    def build(self) -> ExceptionCommandResponse:
        content: Dict[str, Any] = {"error": str(self._exception)}

        command_args: Optional[List[str]] = self._exception.command_args
        problems: List[str] = self._suggestion.problems(command_args) if command_args else []
        if problems:
            content[self.PROBLEMS_KEY] = problems

        suggested_commands: List[str] = self._suggested_commands()
        if suggested_commands:
            content[self.SUGGESTION_KEY] = suggested_commands

        unset_flags: Optional[List[str]] = self._exception.unset_flags
        if unset_flags:
            content[self.UNSET_FLAGS_KEY] = unset_flags

        usage: List[str] = self._usage()
        if usage:
            content[self.USAGE_KEY] = usage

        examples: List[Dict[str, str]] = self._suggestion.examples(command_args) if command_args else []
        if examples:
            content[self.EXAMPLES_KEY] = examples

        executable: str = self._suggestion.executable
        content[self.NEXT_STEPS_KEY] = [
            f"List the commands: {executable} --help",
            f"List the forms of a command: {executable} <command> --help",
        ]

        response: ExceptionCommandResponse = ExceptionCommandResponse(
            description=f"Command execution failed as <{self._exception.IDENTIFIER} ({type(self._exception).__name__})>.",
            content=content,
        )

        return response

    def _suggested_commands(self) -> List[str]:
        """
        Return the registered commands closest to the rejected arguments.
        """
        command_args: Optional[List[str]] = self._exception.command_args
        if not command_args:
            return []

        return self._suggestion.suggest(command_args)

    def _usage(self) -> List[str]:
        """
        Return the forms of the component the user typed, those that have a flag they typed first.
        """
        command_args: Optional[List[str]] = self._exception.command_args
        if not command_args:
            return []

        return self._suggestion.usage(command_args)
