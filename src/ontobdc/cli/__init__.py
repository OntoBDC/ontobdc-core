from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional

DESCRIPTION: Dict[str, str] = {
    "en": "Core entry points of the OntoBDC executable: bootstrap a workspace, print the command tree, show help and report the installed version.",
    "pt": "Pontos de entrada principais do executável OntoBDC: inicializa um workspace, imprime a árvore de comandos, exibe ajuda e informa a versão instalada.",
    "es": "Puntos de entrada principales del ejecutable OntoBDC: inicializa un workspace, imprime el árbol de comandos, muestra la ayuda e informa la versión instalada.",
}

# Set by a caller that pipes this CLI's output somewhere whose real display
# width this process cannot query -- an embedded terminal panel in a
# browser tab, for instance, is neither a TTY nor a fixed 80 columns.
# shutil.get_terminal_size() (used to size the box frame) falls back to a
# guessed 80 columns in that case, and a frame sized for the wrong width
# is far more visibly broken than plain, unframed text ever is, so such a
# caller opts out of the frame entirely rather than risk the mismatch.
BORDERLESS_ENVIRONMENT_VARIABLE: str = "ONTOBDC_CLI_BORDERLESS"


def main() -> None:
    """
    Main entry point for the ontobdc CLI.

    Parses command line arguments and dispatches to the appropriate handler.
    """
    # Imported when the CLI runs, not with this package: whoever imports any module under ontobdc.cli, the ports
    # included, imports this file first, and the command machinery imports those same modules back.
    from ontobdc.cli.adapter.logger import (
        InLineLogger,
        NullLogRepository,
        StandardConsoleLogger,
    )
    from ontobdc.cli.adapter.command import CliCommandRunAdapter
    from ontobdc.cli.adapter.argument import CliGlobalArgumentParserAdapter
    from ontobdc.cli.adapter.renderer import (
        BorderlessTerminalSurfaceAdapter,
        CommandResponseRenderAdapter,
        ResponseWidgetLoaderAdapter,
        TerminalSurfaceAdapter,
    )
    from ontobdc.cli.adapter.parameter_validation import CliParameterValidationOrchestrator
    from ontobdc.cli.adapter.loader import ExceptionCommandResponseLoader
    from ontobdc.cli.domain.port.logger import LogRepositoryPort, LoggerAwarePort
    from ontobdc.cli.domain.model.logger import LogLevel, LogStrategyConfig
    from ontobdc.cli.domain.port.command import CliCommandPort
    from ontobdc.cli.domain.port.context import CliContextPort
    from ontobdc.cli.domain.port.renderer import (
        CommandResponseRendererPort,
        TerminalSurfacePort,
    )
    from ontobdc.cli.domain.exception.command import CliCommandArgumentException
    from ontobdc.cli.domain.response.command import (
        CommandResponse,
        InteractiveCommandResponse,
    )
    from ontobdc.shared.facade.adapter.logger import ActiveLogRepositoryBroker

    # Strip CLI-owned output flags before command routing. Command matching is
    # positional, so renderer and silence flags must never reach accepts().
    global_argument_parser: CliGlobalArgumentParserAdapter = (
        CliGlobalArgumentParserAdapter()
    )
    incoming_args: List[str] = global_argument_parser.strip_output_flags()

    # Build the response renderer up front so both the success and the error
    # paths render through the same collaborators.
    surface: TerminalSurfacePort = (
        BorderlessTerminalSurfaceAdapter()
        if os.environ.get(BORDERLESS_ENVIRONMENT_VARIABLE) == "1"
        else TerminalSurfaceAdapter()
    )
    response_renderer: CommandResponseRendererPort = CommandResponseRenderAdapter(
        widget_loader=ResponseWidgetLoaderAdapter(),
        surface=surface,
    )

    # Keep the logger reference outside the try block so the error path can
    # safely reuse it even when initialization fails partway through startup.
    logger: Optional[LogRepositoryPort] = None
    try:
        # Resolve the output renderer requested by the user. Rich terminal
        # output is the default unless JSON or HTML is explicitly requested.
        render_type: str = 'rich'
        if "--json" in sys.argv:
            render_type = 'json'
        elif "--html" in sys.argv:
            render_type = 'html'

        # Silence suppresses the final command response while still allowing
        # the command pipeline itself to execute normally.
        silent: bool = "--silent" in sys.argv or "-s" in sys.argv

        # Select the logger implementation that matches the chosen renderer.
        # JSON must remain free of console log noise, while rich output keeps
        # logs inline with the terminal presentation surface.
        logger = StandardConsoleLogger()
        if render_type == 'json':
            logger = NullLogRepository()
        elif render_type == 'rich':
            logger = InLineLogger()

        # Consume the global --log-level option before command routing and
        # retain the sanitized argument vector used to resolve the command.
        resolved_log_level: Optional[LogLevel]
        sanitized_incoming_args: List[str]
        resolved_log_level, sanitized_incoming_args = (
            global_argument_parser.consume_log_level(incoming_args)
        )

        # ``<component> <flags...> --help`` is the help of the component.
        sanitized_incoming_args = global_argument_parser.narrow_help_request(
            sanitized_incoming_args
        )

        # Apply an explicit threshold before exposing the logger through the
        # global broker. When --log-level is omitted, the repository keeps
        # LogLevelPolicy.DEFAULT (NOTICE).
        if resolved_log_level is not None:
            _ = LogStrategyConfig(
                log_level=resolved_log_level,
                log_repository=logger,
            )

        # Publish the selected logger through the process-wide broker so
        # lower layers can resolve the same active repository during the run.
        ActiveLogRepositoryBroker.instance().set(logger)

        # Resolve the concrete command from the sanitized arguments. Validation
        # is deliberately deferred because parameter binding happens below.
        cli_command_run: CliCommandPort = CliCommandRunAdapter.make(
            sanitized_incoming_args,
            logger,
            defer_check=True,
        )

        if cli_command_run.METADATA.interactive and render_type != "rich":
            raise CliCommandArgumentException(
                f"Interactive command '{cli_command_run.METADATA.id}' "
                f"does not support {render_type} output."
            )

        # Propagate an explicit global log level into the command context so
        # command-level parameter consumers see the same resolved value.
        if resolved_log_level is not None:
            request: Optional[Any] = getattr(cli_command_run, "_request", None)
            context: Optional[CliContextPort] = getattr(request, "context", None)
            if context is not None:
                context.set_parameter_value("log_level", resolved_log_level)

        # Bind explicit and implicit parameters, then execute only when the
        # command-specific validation stage accepts the resulting context.
        parameter_validator: CliParameterValidationOrchestrator = (
            CliParameterValidationOrchestrator()
        )
        if parameter_validator.check(
            cli_command_run,
            sanitized_incoming_args,
            logger,
        ):
            # Commands that are logger-aware receive a runtime log strategy
            # backed by the same repository selected for this invocation.
            if isinstance(cli_command_run, LoggerAwarePort):
                log_strategy_kwargs: Dict[str, Any] = {"log_repository": logger}
                if resolved_log_level is not None:
                    log_strategy_kwargs["log_level"] = resolved_log_level
                log_strategy = LogStrategyConfig(**log_strategy_kwargs)
                cli_command_run.set_log_strategy(log_strategy)

            # Execute the resolved command after every dependency and parameter
            # required by the command has been configured.
            response: CommandResponse = cli_command_run.run()

            # Render ordinary responses unless --silent was requested.
            # Interactive responses own their terminal interaction and therefore
            # must not be rendered a second time by the outer CLI shell.
            if not silent and not isinstance(
                response,
                InteractiveCommandResponse,
            ):
                response_renderer.render(response, render_type)

            # A fully validated and executed command terminates successfully.
            sys.exit(0)

    except Exception as e:
        # Recover the renderer defensively in case the failure happened before
        # render_type was initialized inside the try block.
        try:
            safe_render_type: str = render_type
        except NameError:
            safe_render_type = "rich"

        # Recover the silence flag for the same early-startup failure scenario.
        try:
            safe_silent: bool = silent
        except NameError:
            safe_silent = False

        # Convert every uncaught CLI failure into the standard command-response
        # model so all renderer modes share the same error presentation path.
        loader: ExceptionCommandResponseLoader = ExceptionCommandResponseLoader(
            e,
            wrap_to_terminal=safe_render_type != "json",
        )
        response: CommandResponse = loader.get()

        # Respect --silent for failures as well; otherwise render the normalized
        # exception response using the safest available renderer and logger.
        if not safe_silent:
            response_renderer.render(response, safe_render_type)

        # Any uncaught exception represents a failed CLI invocation.
        sys.exit(1)
    finally:
        # Always clear process-wide logger state so one invocation cannot leak
        # its active repository into a subsequent command run.
        ActiveLogRepositoryBroker.instance().clear()
