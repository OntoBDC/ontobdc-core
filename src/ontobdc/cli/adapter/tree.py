
import importlib
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import (
    Any,
    Callable,
    ClassVar,
    Dict,
    Iterable,
    List,
    Optional,
    Set,
    Tuple,
    Type,
)

from ontobdc.shared.adapter.loader import CommandLoader
from ontobdc.cli.domain.port.logger import LogRepositoryPort
from ontobdc.cli.domain.port.command import CliCommandPort
from ontobdc.shared.adapter.tree_style import TreeStyle
from ontobdc.shared.adapter.terminal_text import TerminalTextMetrics
from ontobdc.cli.domain.model.command import CliCommandMetadata


class TerminalTreeAdapter:
    """Render an arbitrary nested dict or path list as a generic ASCII tree.

    Pure rendering concern — no command discovery, no usage parsing, no
    filesystem access. Any adapter that needs a classic ``├──`` / ``└──``
    terminal tree can instantiate this class with its own tokens.
    """

    _FLAG_PREFIX: ClassVar[str] = "-"
    _LABEL_INDENT: ClassVar[str] = "  "
    # A usage is broken before a flag, so a flag stays with its value: `--a <value>` / `--b <value>`.
    _LABEL_BREAK: ClassVar["re.Pattern[str]"] = re.compile(r" (?=[-{]|\[(?!<))")
    #: The frame of the panel the tree is drawn in, and the gap at its right.
    _FRAME_WIDTH: ClassVar[int] = 5

    def __init__(
        self,
        root_label: str,
        flag_styler: Callable[[str], str],
        piece_separator: str,
        connector_branch: str,
        connector_leaf: str,
        prefix_branch: str,
        prefix_leaf: str,
    ) -> None:
        self._root_label: str = root_label
        self._flag_styler: Callable[[str], str] = flag_styler
        self._piece_separator: str = piece_separator
        self._connector_branch: str = connector_branch
        self._connector_leaf: str = connector_leaf
        self._prefix_branch: str = prefix_branch
        self._prefix_leaf: str = prefix_leaf

    @classmethod
    def paths_to_trie(
        cls,
        paths: List[List[str]],
    ) -> Dict[str, Dict[str, Any]]:
        """Build a nested trie dict from a list of tokenised paths.

        The **text of every trie node** comes directly from each ``token`` in
        the input path list: for ``["container", "create"]`` the produced
        trie will have the children keys ``"container"`` → ``"create"``
        (via ``dict.setdefault(token, {})``).  The caller of
        :meth:`render_trie` therefore controls all non-root node labels by
        choosing what tokens to put into each path before calling this
        builder.
        """
        trie: Dict[str, Dict[str, Any]] = {}
        for path in paths:
            node: Dict[str, Dict[str, Any]] = trie
            for token in path:
                node = node.setdefault(token, {})
        return trie

    @classmethod
    def _wrap_label(cls, label: str, prefix: str) -> List[str]:
        """
        The lines a label takes in the terminal: it is broken before a flag and never cut, because a usage that
        misses the end of a flag is read as another flag.
        """
        width: int = (
            shutil.get_terminal_size().columns - cls._FRAME_WIDTH
            - TerminalTextMetrics.visible_width(prefix) - len(cls._LABEL_INDENT)
        )
        lines: List[str] = []
        for piece in cls._LABEL_BREAK.split(label):
            if lines and TerminalTextMetrics.visible_width(f"{lines[-1]} {piece}") <= width:
                lines[-1] = f"{lines[-1]} {piece}"
                continue
            lines.append(piece)

        return lines

    def render_paths(self, paths: List[List[str]]) -> str:
        return self.render_trie(self.paths_to_trie(paths))

    def render_trie(self, tree: Dict[str, Dict[str, Any]]) -> str:
        """Render a nested trie dict as a multi-line ASCII tree.

        Node text is placed in **three distinct places** depending on the
        nesting level:

        1. **Root node (first line)**.
           Populated from ``self._root_label`` (mandatory constructor
           argument, no default — the caller is forced to declare what the
           tree represents).  Written once as ``lines = [self._root_label]``
           before recursing into children.

        2. **Leaf and internal nodes (every remaining line)**.
           The inner ``append_nodes`` recursion walks ``tree.keys()``; each
           child's label is the trie **dictionary key itself** (for example
           ``"container"`` or ``"CliContainerCreateCommand"``), styled
           through ``style_token(key)``.  ``style_token`` applies the
           configured ``flag_styler`` to plain tokens and, for compound
           labels that contain ``self._piece_separator`` (e.g.
           ``"-f|--flag"``), splits the value, styles each piece
           independently and rejoins them with the separator.

        Because the render function never invent labels — it only emits
        ``_root_label`` plus the keys of whatever dict was passed in — the
        builder function (:meth:`paths_to_trie`,
        :meth:`CommandTreeAdapter._to_simple_trie` or a caller-supplied
        dict) has full control over every visible string in the final
        output.
        """
        lines: List[str] = [TreeStyle.title(self._root_label)]

        def style_token(token: str) -> str:
            if self._piece_separator not in token:
                return self._flag_styler(token)
            styled_pieces: List[str] = []
            for piece in token.split(self._piece_separator):
                styled_pieces.append(self._flag_styler(piece))
            return self._piece_separator.join(styled_pieces)

        def append_nodes(
            node: Dict[str, Dict[str, Any]], prefix: str
        ) -> None:
            keys: List[str] = list(node.keys())
            for index, key in enumerate(keys):
                is_last: bool = index == len(keys) - 1
                connector: str = (
                    self._connector_leaf if is_last else self._connector_branch
                )
                child_prefix: str = prefix + (
                    self._prefix_leaf if is_last else self._prefix_branch
                )
                label_lines: List[str] = self._wrap_label(key, child_prefix)
                lines.append(f"{TreeStyle.detail(prefix + connector)}{style_token(label_lines[0])}")
                for label_line in label_lines[1:]:
                    lines.append(f"{TreeStyle.detail(child_prefix)}{style_token(self._LABEL_INDENT + label_line)}")
                meta: Dict[str, Any] = node[key]
                if not isinstance(meta, dict):
                    raise TypeError(
                        "Trie child value must be a dict mapping; got "
                        f"{type(meta).__name__}"
                    )
                if "__description__" in meta and meta["__description__"]:
                    raw_description: str = meta["__description__"]
                    terminal_columns: int = shutil.get_terminal_size().columns
                    prefix_visible_width: int = TerminalTextMetrics.visible_width(
                        child_prefix
                    )
                    wrap_width: int = (
                        terminal_columns
                        - self._FRAME_WIDTH
                        - prefix_visible_width
                    )
                    if wrap_width < 1:
                        raise ValueError(
                            "Computed description wrap width is less than 1 "
                            f"(columns={terminal_columns}, prefix_width="
                            f"{prefix_visible_width}, gap={self._FRAME_WIDTH})."
                        )
                    collapsed: str = " ".join(raw_description.split())
                    all_lines: List[str] = []
                    cursor: int = 0
                    total: int = len(collapsed)
                    while cursor < total:
                        take: int = 1
                        while (
                            cursor + take <= total
                            and TerminalTextMetrics.visible_width(
                                collapsed[cursor : cursor + take]
                            )
                            <= wrap_width
                        ):
                            take += 1
                        slice_end: int = cursor + take - 1
                        chunk: str = collapsed[cursor:slice_end]
                        if (
                            slice_end < total
                            and chunk.rfind(" ") > 0
                        ):
                            space_at: int = chunk.rfind(" ")
                            chunk = chunk[:space_at]
                            slice_end = cursor + space_at + 1
                        if chunk.strip():
                            all_lines.append(chunk.strip())
                        cursor = slice_end
                        while cursor < total and collapsed[cursor] == " ":
                            cursor += 1
                    for wrapped_line in all_lines:
                        lines.append(TreeStyle.detail(child_prefix + wrapped_line))
                child: Dict[str, Dict[str, Any]] = {
                    child_key: child_value
                    for child_key, child_value in meta.items()
                    if not child_key.startswith("__")
                }
                if child:
                    append_nodes(child, child_prefix)

        append_nodes(tree, "")
        return "\n".join(lines)


class CommandTreeAdapter:
    """Discover registered CLI commands and expose structured descriptions.

    CommandTreeAdapter owns one single responsibility: walk the plugin
    directories and collect ``CliCommandPort`` classes grouped by logical
    component. It does **not** own ASCII rendering; that is delegated to
    :class:`TerminalTreeAdapter` so rendering concerns stay reusable.
    """

    #: The module whose commands are the flags of the program itself, and not a command typed after it.
    ROOT_MODULE: ClassVar[str] = "cli"
    NO_EXCLUDED_COMMAND_IDS: ClassVar[Tuple[str, ...]] = ()
    NO_EXECUTABLE_ALIASES: ClassVar[Tuple[str, ...]] = ()
    NO_COMMAND_CLASSES: ClassVar[Tuple[Tuple[str, Type[CliCommandPort]], ...]] = ()

    def __init__(
        self,
        logger: LogRepositoryPort,
        root_package: str,
        executable: str,
        excluded_command_ids: Tuple[str, ...] = NO_EXCLUDED_COMMAND_IDS,
        command_classes: Iterable[Tuple[str, Type[CliCommandPort]]] = NO_COMMAND_CLASSES,
        executable_aliases: Tuple[str, ...] = NO_EXECUTABLE_ALIASES,
    ) -> None:
        self._executable: str = executable
        self._root_package: str = root_package
        self._excluded_ids: Set[str] = set(excluded_command_ids)
        self._executable_aliases: Tuple[str, ...] = tuple(executable_aliases)
        explicit_pairs: List[Tuple[str, Type[CliCommandPort]]] = list(command_classes)
        self._root_scan_dir: str = CommandTreeAdapter.get_package_root_dir(
            root_package=root_package,
            executable=executable,
        )
        self._logger: LogRepositoryPort = logger
        self._explicit_commands: List[Tuple[str, Type[CliCommandPort]]] = explicit_pairs
        self._tree_renderer: TerminalTreeAdapter = self._terminal_tree(executable)

    @staticmethod
    def _terminal_tree(root_label: str) -> TerminalTreeAdapter:
        """The renderer of the tree of the commands, with the root named after the program."""
        return TerminalTreeAdapter(
            root_label=root_label,
            flag_styler=TreeStyle.name,
            piece_separator=" | ",
            connector_branch="├── ",
            connector_leaf="└── ",
            prefix_branch="│   ",
            prefix_leaf="    ",
        )

    @staticmethod
    def get_package_root_dir(
        root_package: str,
        executable: Optional[str] = None,
    ) -> str:
        """
        Resolve the absolute filesystem directory of ``root_package``.

        Works for **any** installed package, not just the ontobdc runtime.
        The strategy mirrors what :meth:`ConfigDataAdapter.get_script_dir`
        already does for ``ontobdc``, but parameterised on the caller's
        ``root_package`` so downstream projects such as InfoBIM can also
        walk their plugin/command trees without the caller having to
        ``chdir`` into the repository source root.

        Priority order:

        1. If the package is importable and exposes ``__path__``, iterate
           every entry and return the first one that contains the canonical
           subdirectories a package of this kind ships (``cli`` + ``shared``
           for the ontobdc executable, or ``cli`` for anything else — that
           is the minimum the CLI tree scanner relies on).
        2. Otherwise fall back to ``pip show <package-name> | grep Location``
           and append the package name.
        3. Last resort: the directory that contains the *caller* module of
           this adapter (keeps behaviour unchanged for editable installs
           whose subprocess step is unavailable or broken).
        """
        canonical_dirs: Tuple[str, ...]
        if executable == "ontobdc":
            canonical_dirs = ("cli", "shared")
        else:
            canonical_dirs = ("cli",)

        try:
            imported = importlib.import_module(root_package)
            if hasattr(imported, "__path__"):
                for package_path in list(imported.__path__):
                    candidate: Path = Path(package_path).expanduser().resolve()
                    if all(
                        (candidate / directory_name).is_dir()
                        for directory_name in canonical_dirs
                    ):
                        return str(candidate)

                fallback_path = list(imported.__path__)[0]
                return str(Path(fallback_path).expanduser().resolve())
        except Exception:
            pass

        try:
            location: str = (
                subprocess.check_output(["pip", "show", root_package])
                .decode("utf-8")
                .split("Location:")
            )[1].strip().splitlines()[0].strip()
            if location:
                return os.path.join(location, root_package)
        except Exception:
            pass

        script_dir: str = os.path.dirname(os.path.abspath(__file__))
        module_root: str = os.path.abspath(os.path.join(script_dir, "..", ".."))
        return module_root

    def describe(self) -> Dict[str, Dict[str, Any]]:
        discovered: Dict[str, List[Type[CliCommandPort]]] = self._discover()
        return self._to_description(discovered)

    def discover(self) -> Dict[str, List[Type[CliCommandPort]]]:
        """The raw command classes behind `describe()`, grouped by module,
        before they are reduced to plain description/argument dicts -- lets
        a caller inspect a command's own Python attributes (such as a
        proxy's declared loader for its real, privately-housed commands),
        not just its declared METADATA."""
        return self._discover()

    def discover_command_paths(self) -> List[List[str]]:
        discovered: Dict[str, List[Type[CliCommandPort]]] = self._discover()
        paths: List[List[str]] = []
        for module, commands in discovered.items():
            for command_class in commands:
                metadata: CliCommandMetadata = command_class.METADATA
                command_forms: List[str] = []
                # What is typed after the program is the module (``ontobdc container --inspect``), and not the id of the command;
                # the commands of the ``cli`` module are the flags of the program itself (``ontobdc --help``).
                if module != self.ROOT_MODULE:
                    command_forms.append(module)
                arguments: List[Dict[str, Any]] = list(metadata.arguments)
                for argument_definition in arguments:
                    accepts: List[str] = list(argument_definition["accepts"])
                    valued_raw: Any = argument_definition.get("valued", False)
                    valued: bool = bool(valued_raw)
                    flag_joined: str = " | ".join(accepts)
                    command_forms.append(flag_joined)
                paths.append(command_forms)
        for alias in self._executable_aliases:
            alias_prefix: List[str] = [alias]
            sibling_paths: List[List[str]] = []
            for base in paths:
                without_executable: List[str] = list(base)
                sibling_paths.append(alias_prefix + without_executable)
            paths.extend(sibling_paths)
        return paths

    def catalog(self) -> List[Dict[str, Any]]:
        """
        The commands discovered, as data: for each one the program it runs under, its module, its id and description, and
        its arguments, each with the flags it accepts, whether it takes a value, whether it is optional, what the value
        is called and what the argument does, and the examples of it. It is what the tree of the commands is drawn from,
        and what a caller that is not a terminal reads in place of the drawing.
        """
        entries: List[Dict[str, Any]] = []
        module: str
        for module, commands in self._discover().items():
            command_class: Type[CliCommandPort]
            for command_class in commands:
                metadata: CliCommandMetadata = command_class.METADATA
                entries.append({
                    "program": self._executable,
                    "module": module,
                    "id": metadata.id,
                    "description": str(metadata.description),
                    "arguments": [
                        {
                            "accepts": list(argument["accepts"]),
                            "valued": bool(argument.get("valued", False)),
                            "optional": bool(argument.get("optional", False)),
                            "value_optional": bool(argument.get("value_optional", False)),
                            "description": str(argument["description"]),
                            "parameter": str(argument["parameter"]) if argument.get("parameter") else None,
                            "type": str(argument["type"]) if argument.get("type") else None,
                        }
                        for argument in metadata.arguments
                    ],
                    "examples": [dict(example) for example in metadata.examples],
                })
        return entries

    def help_content(self, usage: str) -> Dict[str, Any]:
        """The content of a response that lists the commands: how to use them, and the catalog."""
        return {"Usage": usage, "Commands": self.catalog()}

    def render(self) -> str:
        return self.render_catalog(self.catalog())

    @classmethod
    def render_catalog(cls, catalog: List[Dict[str, Any]]) -> str:
        """
        The tree of the commands of a catalog, as the terminal shows it: the program at the root, a branch for each module
        and under it the usage of each command with its description.

        Raises:
            ValueError: the catalog has the commands of more than one program, which the tree cannot show under one root.
        """
        programs: Set[str] = {str(entry["program"]) for entry in catalog}
        if len(programs) > 1:
            raise ValueError(f"A tree has one program at its root, and the catalog has {sorted(programs)}.")

        description: Dict[str, Dict[str, Any]] = {}
        entry: Dict[str, Any]
        for entry in catalog:
            description.setdefault(str(entry["module"]), {})[str(entry["id"])] = {
                "name": str(entry["id"]),
                "description": str(entry["description"]),
                "arguments": [
                    {
                        "flag": "|".join(argument["accepts"]),
                        "valued": argument["valued"],
                        "optional": argument["optional"],
                        "value_optional": argument["value_optional"],
                        "description": argument["description"],
                        "parameter": argument["parameter"],
                        "type": argument["type"],
                    }
                    for argument in entry["arguments"]
                ],
            }
        root: str = next(iter(programs)) if programs else ""
        return cls._terminal_tree(root).render_trie(cls._to_simple_trie(description))

    def _discover(self) -> Dict[str, List[Type[CliCommandPort]]]:
        discovered: Dict[str, List[Type[CliCommandPort]]] = {}
        if self._explicit_commands:
            for component, command_class in self._explicit_commands:
                metadata: CliCommandMetadata = command_class.METADATA
                if self._is_excluded(command_class, metadata):
                    continue
                component_list: List[Type[CliCommandPort]] = discovered.setdefault(component, [])
                component_list.append(command_class)
            return discovered
        for module in self._scan_module():
            commands: List[Type[CliCommandPort]] = CommandLoader(
                module, self._logger, self._root_package,
            ).get_all()
            filtered: List[Type[CliCommandPort]] = []
            for command_class in commands:
                command_metadata: CliCommandMetadata = command_class.METADATA
                if self._is_excluded(command_class, command_metadata):
                    continue
                filtered.append(command_class)
            if filtered:
                discovered[module] = filtered
        return discovered

    def _is_excluded(
        self, command_class: Type[CliCommandPort], metadata: CliCommandMetadata,
    ) -> bool:
        if metadata.id in self._excluded_ids:
            return True

        # A command can mark itself hidden from every tree view (not just
        # whichever one a caller happened to configure) by listing its own
        # id in its own EXCLUDED_COMMAND_IDS -- the one existing case is a
        # "welcome"/"hello" command whose entire purpose is to print this
        # same tree, so showing it as an entry inside the tree it renders
        # would be self-referential noise.
        own_exclusions: Tuple[str, ...] = tuple(
            getattr(command_class, "EXCLUDED_COMMAND_IDS", ())
        )
        return metadata.id in own_exclusions

    def _scan_module(self) -> List[str]:
        discovered: List[str] = []
        base_dir: str = self._root_scan_dir

        for entry in sorted(os.listdir(base_dir)):
            if entry.startswith(".") or entry.startswith("_") or entry == "__pycache__":
                continue

            entry_path: str = os.path.join(base_dir, entry)
            if not os.path.isdir(entry_path):
                continue

            resource_dir: str = os.path.join(entry_path, "plugin")
            if not os.path.isdir(resource_dir):
                continue

            resource_dir = os.path.join(resource_dir, "command")
            if not os.path.isdir(resource_dir):
                continue
            directory_entries: List[str] = sorted(os.listdir(resource_dir))
            only_proxy_placeholder: bool = (
                len(directory_entries) == 1 and directory_entries[0] == "proxy.py"
            )
            if only_proxy_placeholder:
                continue
            discovered.append(entry)

        return discovered

    @staticmethod
    def _to_description(
        discovered: Dict[str, List[Type[CliCommandPort]]],
    ) -> Dict[str, Dict[str, Any]]:
        tree: Dict[str, Dict[str, Any]] = {}
        for module, commands in discovered.items():
            tree[module] = {}
            for command_class in commands:
                key: str = command_class.__name__
                metadata: CliCommandMetadata = command_class.METADATA
                description_text: str = str(metadata.description)
                arguments_raw: List[Dict[str, Any]] = list(metadata.arguments)
                arguments_out: List[Dict[str, Any]] = []
                for argument_definition in arguments_raw:
                    accepts_value: Any = argument_definition["accepts"]
                    accepts: List[str] = list(accepts_value)
                    valued_raw: Any = argument_definition.get("valued", False)
                    valued: bool = bool(valued_raw)
                    optional_raw: Any = argument_definition.get("optional", False)
                    optional: bool = bool(optional_raw)
                    description_raw: Any = argument_definition["description"]
                    parameter_raw: Any = argument_definition.get("parameter")
                    type_raw: Any = argument_definition.get("type")
                    arguments_out.append({
                        "flag": "|".join(accepts),
                        "valued": valued,
                        "optional": optional,
                        "value_optional": bool(argument_definition.get("value_optional", False)),
                        "description": str(description_raw),
                        "parameter": str(parameter_raw) if parameter_raw else None,
                        "type": str(type_raw) if type_raw else None,
                    })
                tree[module][key] = {
                    "name": key,
                    "description": description_text,
                    "arguments": arguments_out,
                }
        return tree

    @staticmethod
    def _to_simple_trie(
        description: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Dict[str, Any]]:
        """Build the two-level display trie used by the tree surface.

        The ``description`` mapping is the output of
        :meth:`_to_description` and contains, for each logical module and
        command class, the user-facing labels of the command and its
        arguments.  The trie is shaped as follows:

        * **First level** — the logical module / component name
          (``"cli"``, ``"container"``, ``"context"`` …), taken verbatim from
          the outer keys of ``description`` (one entry per plugin folder).
        * **Second level** — the **inline argument usage** only.  The
          command class name is deliberately omitted from the tree label;
          readers identify commands by their usage shape.  Every declared
          argument is rendered with its joined accept string, suffixed by
          ``<value>`` when ``valued`` is true.  Decorators accumulate on a
          best-effort basis:

          - multi-form arguments (``len(accepts) > 1``) are wrapped in
            ``{a|b|c}``;
          - an argument whose flag may come without a value (``value_optional:
            True``) shows the value in brackets, ``--entity [<value>]``;
          - optional arguments (explicit ``optional: True`` on the argument
            definition) are additionally wrapped in ``[ … ]`` so a
            multi-form optional valued argument ends up as
            ``[{a|b|c} <value>]`` after both wrappers are applied in
            order.  ``optional: False`` or an absent ``optional`` key are
            treated the same way: the argument is mandatory and its usage
            line carries no ``[]`` wrapper.

          A command that declares no arguments at all (the bare
          executable) is labelled ``(no arguments)`` instead of an empty
          line.

          The corresponding command description is carried in the child
          dict under the reserved ``"__description__"`` key and is emitted
          right below the usage line in
          :meth:`TerminalTreeAdapter.render_trie` using the configured
          grey style.
        """
        trie: Dict[str, Dict[str, Any]] = {}
        for module, commands in description.items():
            module_node: Dict[str, Any] = trie.setdefault(module, {})
            for _command_key, command_info in commands.items():
                argument_parts: List[str] = []
                for arg in command_info["arguments"]:
                    flag: str = arg["flag"]
                    if arg["valued"]:
                        flag = f"{flag} [<value>]" if arg["value_optional"] else f"{flag} <value>"
                    is_multi_form: bool = "|" in arg["flag"]
                    is_optional: bool = arg["optional"]
                    if is_multi_form:
                        flag = f"{{{flag}}}"
                    if is_optional:
                        flag = f"[{flag}]"
                    argument_parts.append(flag)
                command_label: str = " ".join(argument_parts) or "(no arguments)"
                command_node: Dict[str, Any] = {"__description__": command_info["description"]}
                module_node[command_label] = command_node
        return trie
