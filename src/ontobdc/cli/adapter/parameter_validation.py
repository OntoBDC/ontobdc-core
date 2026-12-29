from __future__ import annotations

from typing import Any, List, Optional, Set, Tuple

from ontobdc.shared.adapter.loader import ParameterLoader
from ontobdc.cli.domain.port.logger import LogRepositoryPort, LoggerAwarePort
from ontobdc.cli.domain.model.logger import LogStrategyConfig
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.cli.domain.port.context import CliContextPort
from ontobdc.shared.domain.port.loader import RootPackagesAwarePort
from ontobdc.cli.domain.exception.command import CliCommandArgumentException


class CliParameterValidationOrchestrator:
    """Orchestrates the binding and validation of CLI parameters before a
    command ``run()`` executes.

    This class groups the four tightly-coupled parameter-resolution steps
    that were previously loose module-level functions, keeping the CLI
    entry-point lean and the flow cohesive:

    1. *Explicit valued flags* are read from ``incoming_args`` and written
       to the ``CliContextPort`` (``--container urn:...`` becomes
       ``context["container"] = "urn:..."``).
    2. *Required parameter names* are harvested from the command's
       ``METADATA.arguments`` so parameter strategies that are not declared
       by the command are skipped (they would run, but write to context
       keys the command never reads -- a waste at best, misleading at
       worst).
    3. Every ``ParameterStrategy`` declared by the ``ParameterLoader`` and
       matched to the required names is *configured* for this environment
       (logger, prompt callbacks) and then *executed* against the context
       (the "implicit parameter" stage that derives values from defaults,
       env vars, container config, or resolved paths).
    4. The command's own ``check()`` runs last -- if it returns False the
       orchestrator raises ``CliCommandArgumentException`` so the caller
       (``main``) can print the failure and exit.

    The orchestrator is stateless: every input is passed as an argument and
    the same instance is safe to reuse across multiple command runs.
    """

    def check(
        self,
        cli_command_run: CliCommandPort,
        incoming_args: List[str],
        logger: LogRepositoryPort,
        parameter_loader: Optional[ParameterLoader] = None,
    ) -> bool:
        """Return True when ``cli_command_run`` has valid inputs to execute.

        Raises :class:`CliCommandArgumentException` whenever parameter
        binding ran but the command's own ``check()`` still rejects the
        context -- this is the public entry-point the CLI ``main()`` calls
        before dispatching to :meth:`CliCommandPort.run`.
        """
        request: Optional[Any] = getattr(cli_command_run, "_request", None)
        context: Optional[CliContextPort] = getattr(request, "context", None)
        if context is None:
            return True

        self.apply_explicit_parameter_values(cli_command_run, incoming_args, context)

        if parameter_loader is None:
            parameter_loader = ParameterLoader(logger=logger)

        parameter_strategies: List[Any] = parameter_loader.get_all()
        required_parameter_names: Set[str] = self.resolve_required_parameter_names(
            cli_command_run
        )

        for parameter_strategy in parameter_strategies:
            parameter_name: Optional[str] = self.resolve_parameter_name(parameter_strategy)
            if parameter_name is None or parameter_name not in required_parameter_names:
                continue

            self.configure_parameter_strategy(
                parameter_strategy,
                logger,
                parameter_loader.root_packages,
            )
            parameter_strategy.execute(context)

        if not cli_command_run.check():
            raise CliCommandArgumentException(
                f"Invalid command arguments: {incoming_args}",
                command_args=incoming_args,
                unset_flags=self.resolve_unset_flags(cli_command_run, context),
            )

        return True

    def resolve_unset_flags(
        self,
        cli_command_run: CliCommandPort,
        context: CliContextPort,
    ) -> List[str]:
        """Return the valued flags the command declares whose parameter is
        still unset after binding, so a rejected invocation can say what it
        may be missing: a flag the user did not give and no parameter
        strategy could derive from the environment.
        """
        metadata: Optional[Any] = getattr(cli_command_run, "METADATA", None)
        arguments: Any = getattr(metadata, "arguments", [])
        if not isinstance(arguments, list):
            return []

        unset_flags: List[str] = []
        argument_definition: Any
        for argument_definition in arguments:
            if not isinstance(argument_definition, dict):
                continue
            if not bool(argument_definition.get("valued", False)):
                continue

            accepts: Any = argument_definition.get("accepts", [])
            flags: List[str] = [
                flag for flag in accepts
                if isinstance(accepts, list) and isinstance(flag, str) and flag.startswith("--")
            ]
            if not flags:
                continue

            parameter_name: str = str(
                argument_definition.get("parameter") or flags[0][2:].replace("-", "_")
            )
            if context.get_parameter_value(parameter_name) is None:
                unset_flags.append(flags[0])

        return unset_flags

    def apply_explicit_parameter_values(
        self,
        cli_command_run: CliCommandPort,
        incoming_args: List[str],
        context: CliContextPort,
    ) -> None:
        """Copy every valued long-flag (``--foo value``) declared by the
        command's ``METADATA`` into ``context``. The optional ``parameter``
        metadata entry owns the context key; otherwise the flag's snake_case
        name is used.

        Bails silently when the command declares no ``arguments`` list, no
        valued entries, or when the user did not supply a value token after
        the flag -- the later ``check()`` stage is responsible for turning
        missing-but-required values into user-visible errors.
        """
        metadata: Optional[Any] = getattr(cli_command_run, "METADATA", None)
        arguments: Any = getattr(metadata, "arguments", [])
        if not isinstance(arguments, list):
            return

        argument_definition: Any
        for argument_definition in arguments:
            if not isinstance(argument_definition, dict):
                continue
            if not bool(argument_definition.get("valued", False)):
                continue

            accepts: Any = argument_definition.get("accepts", [])
            if not isinstance(accepts, list):
                continue

            accepted_flag: Any
            for accepted_flag in accepts:
                if not isinstance(accepted_flag, str) or not accepted_flag.startswith("--"):
                    continue
                if accepted_flag not in incoming_args:
                    continue

                accepted_flag_index: int = incoming_args.index(accepted_flag)
                next_index: int = accepted_flag_index + 1
                if next_index >= len(incoming_args):
                    return

                parameter_name: str = str(
                    argument_definition.get("parameter")
                    or accepted_flag[2:].replace("-", "_")
                )
                context.set_parameter_value(
                    parameter_name,
                    incoming_args[next_index],
                )
                break

    def resolve_required_parameter_names(
        self,
        cli_command_run: CliCommandPort,
    ) -> Set[str]:
        """Return the parameter keys the command's ``METADATA`` declares.

        Parameter strategies whose ``METADATA.name`` is not in this set are
        skipped during the implicit stage, which keeps the parameter
        pipeline deterministic and avoids leaking shared strategies into
        commands that never asked for them. An explicit ``parameter`` entry
        takes precedence over the long flag's derived snake_case name.
        """
        metadata: Optional[Any] = getattr(cli_command_run, "METADATA", None)
        arguments: Any = getattr(metadata, "arguments", [])
        if not isinstance(arguments, list):
            return set()

        required_parameter_names: Set[str] = set()
        argument_definition: Any
        for argument_definition in arguments:
            if not isinstance(argument_definition, dict):
                continue
            if not bool(argument_definition.get("valued", False)):
                continue

            accepts: Any = argument_definition.get("accepts", [])
            if not isinstance(accepts, list):
                continue

            explicit_parameter_name: Any = argument_definition.get("parameter")
            if (
                isinstance(explicit_parameter_name, str)
                and explicit_parameter_name.strip()
            ):
                required_parameter_names.add(explicit_parameter_name.strip())
                continue

            accepted_flag: Any
            for accepted_flag in accepts:
                if not isinstance(accepted_flag, str) or not accepted_flag.startswith("--"):
                    continue
                required_parameter_names.add(accepted_flag[2:].replace("-", "_"))

        return required_parameter_names

    def resolve_parameter_name(self, parameter_strategy: Any) -> Optional[str]:
        """Return the normalized snake_case parameter name a parameter
        strategy wants to own, or ``None`` when the strategy has no
        ``METADATA.name``.
        """
        metadata: Optional[Any] = getattr(parameter_strategy, "METADATA", None)
        parameter_name: Any = getattr(metadata, "name", None)
        if not isinstance(parameter_name, str):
            return None

        normalized_parameter_name: str = parameter_name.strip()
        if not normalized_parameter_name:
            return None

        return normalized_parameter_name

    def configure_parameter_strategy(
        self,
        parameter_strategy: Any,
        logger: LogRepositoryPort,
        root_packages: Tuple[str, ...],
    ) -> None:
        """Attach to a parameter strategy what it declares support for:
        the logger via the ``LoggerAwarePort`` marker port, and the
        packages plugins are discovered in via ``RootPackagesAwarePort``.

        A strategy that loads plugins of its own gets the same scope the
        parameter loader was given, which is the executable's own: an
        executable reusing this runtime registers plugins under its own
        package, and a strategy searching only this one would never find
        them.
        """
        if isinstance(parameter_strategy, LoggerAwarePort):
            parameter_strategy.set_log_strategy(
                LogStrategyConfig(
                    log_repository=logger,
                )
            )

        if isinstance(parameter_strategy, RootPackagesAwarePort):
            parameter_strategy.set_root_packages(root_packages)
