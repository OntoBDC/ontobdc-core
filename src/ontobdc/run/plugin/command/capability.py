import json
from typing import Any, ClassVar, Dict, List, Optional

from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.cli.domain.model.command import CliCommandMetadata
from ontobdc.shared.adapter.loader import ResolverLoader
from ontobdc.shared.adapter.resolver import StrategyParamResolver
from ontobdc.shared.adapter.capability import Capability, CapabilityExecutor
from ontobdc.cli.domain.request.command import CliCommandRequest
from ontobdc.cli.domain.response.command import RunCommandResponse


class RunCapabilityCommand(CliCommandPort):
    """
    Execute a capability selected explicitly by its identifier.

    Any other ``--<input> <value>`` pair is an input of that capability: the
    flag names a property of its ``input_schema`` (dashes read as
    underscores) and the value is converted to the type the schema declares.
    A flag the capability does not declare is an error.
    """

    METADATA: CliCommandMetadata = CliCommandMetadata(
        id="capability",
        logical_component="run",
        description=(
            "Execute a capability by its identifier. Its inputs are given "
            "as --<input> <value> flags."
        ),
        depends_on=None,
        arguments=[
            {
                "accepts": [
                    "--capability",
                ],
                "valued": True,
                "parameter": "capability_id",
                "description": (
                    "Canonical identifier of the capability to run, as "
                    "declared in its METADATA.id."
                ),
                "type": "str",
            },
            {
                "accepts": [
                    "--container",
                ],
                "optional": True,
                "valued": True,
                "parameter": "container",
                "description": (
                    "Select which container the capability executes "
                    "against, either by its storage identifier or by a "
                    "filesystem path. When omitted, resolve the container "
                    "from the current working directory."
                ),
                "type": "str",
            },
        ],
    )

    CONTAINER_FLAG: ClassVar[str] = "--container"
    CAPABILITY_FLAG: ClassVar[str] = "--capability"
    FSM_FLAG: ClassVar[str] = "--fsm"

    def __init__(self, request: CliCommandRequest) -> None:
        self._request: CliCommandRequest = request

    @staticmethod
    def accepts(args: List[str]) -> bool:
        """
        Match the run command, with or without its optional container selector.
        """
        if not args or args[0] != "run":
            return False

        return RunCapabilityCommand._matches(args[1:])

    def check(self) -> bool:
        if not self._matches(self._request.command_args):
            return False

        target_capability: Any = self._request.context.get_parameter_value(
            "target_capability"
        )
        return isinstance(target_capability, Capability)

    @staticmethod
    def _matches(scoped_args: List[str]) -> bool:
        """
        Report whether these scoped args are --capability <id> with an
        optional --container <id-or-path>, in either order.

        The selector and the action are independent flags, not positions --
        which one a user writes first is not part of the command's meaning.
        """
        # A machine is run by `run --fsm`: the flag is never an input of a capability.
        if RunCapabilityCommand.FSM_FLAG in scoped_args[0::2]:
            return False

        remaining: List[str] = list(scoped_args)
        capability_id: Optional[str] = RunCapabilityCommand._extract(
            remaining, RunCapabilityCommand.CAPABILITY_FLAG
        )
        if capability_id is None:
            return False

        if RunCapabilityCommand.CONTAINER_FLAG in remaining:
            if RunCapabilityCommand._extract(
                remaining, RunCapabilityCommand.CONTAINER_FLAG
            ) is None:
                return False

        return RunCapabilityCommand._input_pairs(remaining) is not None

    @staticmethod
    def _input_pairs(remaining: List[str]) -> Optional[Dict[str, str]]:
        """
        The ``--<input> <value>`` pairs left once the command's own flags are
        taken out, or None when what is left is not made only of such pairs.
        """
        if len(remaining) % 2 != 0:
            return None

        pairs: Dict[str, str] = {}
        for index in range(0, len(remaining), 2):
            flag: str = remaining[index]
            value: str = remaining[index + 1]
            if not flag.startswith("--") or len(flag) == 2 or not value.strip():
                return None
            name: str = flag[2:].replace("-", "_")
            if name in pairs:
                return None
            pairs[name] = value

        return pairs

    def _inputs(self, capability: Capability) -> Dict[str, Any]:
        """
        The capability inputs given as flags, converted to the types its
        ``input_schema`` declares.
        """
        remaining: List[str] = list(self._request.command_args)
        self._extract(remaining, self.CAPABILITY_FLAG)
        self._extract(remaining, self.CONTAINER_FLAG)
        pairs: Optional[Dict[str, str]] = self._input_pairs(remaining)
        if pairs is None:
            raise ValueError(f"Invalid capability inputs: {remaining}")

        properties: Dict[str, Any] = capability.metadata.input_schema.get("properties", {})
        inputs: Dict[str, Any] = {}
        for name, raw in pairs.items():
            if name not in properties:
                raise ValueError(
                    f"Capability {capability.metadata.id} has no input '{name}'. "
                    f"Its inputs: {', '.join(sorted(properties)) or 'none'}."
                )
            inputs[name] = self._convert(name, raw, properties[name].get("type"))

        return inputs

    @staticmethod
    def _convert(name: str, raw: str, declared: Any) -> Any:
        """
        The value of a flag as the type its input declares.
        """
        value: str = raw.strip()
        if declared == "integer":
            try:
                return int(value)
            except ValueError:
                raise ValueError(f"Input {name} must be an integer, got '{raw}'.")
        if declared == "boolean":
            if value not in ("true", "false"):
                raise ValueError(f"Input {name} must be true or false, got '{raw}'.")
            return value == "true"
        if declared == "object":
            try:
                parsed: Any = json.loads(value)
            except ValueError:
                raise ValueError(f"Input {name} must be a JSON object, got '{raw}'.")
            if not isinstance(parsed, dict):
                raise ValueError(f"Input {name} must be a JSON object, got '{raw}'.")
            return parsed
        if declared == "string":
            return value
        raise ValueError(
            f"Input {name} declares the type {declared!r}, which cannot be given as a flag."
        )

    @staticmethod
    def _extract(remaining: List[str], flag: str) -> Optional[str]:
        """
        Remove and return the value following flag in remaining, or None
        when the flag is absent or has no value after it.
        """
        if flag not in remaining:
            return None

        index: int = remaining.index(flag)
        if index + 1 >= len(remaining):
            return None

        value: str = remaining[index + 1]
        if not value.strip():
            return None

        del remaining[index:index + 2]
        return value.strip()

    def run(self) -> RunCommandResponse:
        context: CliContextPort = self._request.context
        capability_id: str = str(
            context.get_parameter_value("capability_id") or ""
        ).strip()
        target_capability_value: Any = context.get_parameter_value(
            "target_capability"
        )
        if not isinstance(target_capability_value, Capability):
            raise ValueError("Target capability was not resolved.")

        inputs: Dict[str, Any] = self._inputs(target_capability_value)
        # The inputs belong to this run only: what the context held before is
        # put back, so nothing a flag gave is left in the saved context.
        before: Dict[str, Any] = {
            name: context.get_parameter_value(name)
            for name in inputs
            if context.has_parameter(name)
        }
        for name, value in inputs.items():
            context.set_parameter_value(name, value)

        try:
            result: Dict[str, Any] = CapabilityExecutor.execute(
                target_capability_value,
                context,
                StrategyParamResolver(ResolverLoader()),
            )
        finally:
            for name in inputs:
                if name in before:
                    context.set_parameter_value(name, before[name])
                else:
                    context.delete_parameter(name)

        return RunCommandResponse(
            title="OntoBDC Run",
            description="Capability executed successfully.",
            content={
                "capability_id": capability_id,
                "result": result,
            },
        )
