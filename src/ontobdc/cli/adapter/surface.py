from __future__ import annotations

from io import StringIO
from typing import Any, Dict, List, Optional, Tuple, Type

from rich import box as rich_box
from rich.color import Color
from rich.console import Console
from rich.panel import Panel
from rich.style import Style
from rich.text import Text

from ontobdc.cli.component.tile.markdown import MarkdownBodyTile
from ontobdc.shared.adapter.terminal_text import TerminalTextMetrics
from ontobdc.shared.adapter.surface.palette import SurfacePalette
from ontobdc.shared.domain.port.component import ComponentPort, TerminalTileRenderable
from ontobdc.shared.adapter.surface.selector import DefaultSurfaceLayoutSelector
from ontobdc.shared.domain.model.surface import (
    ComponentPlacementDefinition,
    RegionDefinition,
    RegionRole,
    SurfaceCapacity,
    SurfaceDefinition,
)


class TerminalSurfaceRenderer:
    """Render a ``SurfaceDefinition`` onto the terminal as a single unified
    UX frame that mirrors the HTML presentation layer layout.

    The layout is a single outer border (the "moldura") that encloses three
    vertical bands — **OperationRegion** (top chrome), **ContentRegion**
    (body, full-width by default), and **PinnedRegion** (bottom chrome) —
    plus any ``PresentationRegion`` tiles, which are drawn inside the
    ContentRegion's body area.

    How the "buracos na linha" work (exactly the HTML chrome mapping):

    * The **top border** is normally ``┌──────────────────────────────────┐``.
      Any tile placed in the **OperationRegion** *opens a cutout* in that
      top border line and sits flush inside the frame at that column
      offset, replacing the border glyphs with the tile's rendered content.
      This matches the HTML operation bar where the OntoBDC logo tile is
      the first element — the logo tile becomes the top-left cutout.
    * The **bottom border** is normally ``└──────────────────────────────────┘``.
      Any tile placed in the **PinnedRegion** opens a cutout in that bottom
      border line just like the top chrome.
    * The **ContentRegion** is always inner full-width (minus the two
      ``│`` side borders and one char of inner padding on each side), so
      a content tile "tenta pegar toda a largura, a menos que haja
      configuração contrária", as requested.
    * The *entire* border (top line, left/right verticals, bottom line)
      is rendered with a UX-tinted ANSI foreground color when
      ``color=True``, matching the HTML UI's theme-aware chrome.

    Tiles are still resolved via ``ComponentLoader.match_tile_class`` with
    the TerminalTileRenderable preference, exactly like the previous
    renderer — no architecture was replaced, only the framing math and
    region-to-band mapping changed to the HTML-like UX layout.
    """

    _PALETTE: Dict[str, Tuple[int, int, int]] = SurfacePalette.THEMES

    _BUILTIN_LOGO_TILE_IRI: str = "http://datacenter.app.br/ontology/ontobdc/domain/view.ttl#LogoTile"
    _BODY_TILE_IRI: str = "urn:ontobdc:terminal:tile:markdown-body"
    _OPERATION_OVERRIDE_TILE_IRI: str = "urn:ontobdc:terminal:tile:operation-override"

    def __init__(
        self,
        *,
        component_loader: Optional[Any] = None,
        color: bool = True,
        theme: str = "ontobdc",
        tiles: Optional[Dict[str, TerminalTileRenderable]] = None,
    ) -> None:
        self._loader: Any = component_loader or None
        self._color: bool = bool(color)
        self._theme_key: str = SurfacePalette.normalize(theme)
        self._tiles: Dict[str, TerminalTileRenderable] = dict(tiles or {})
        self._tile_cache: Dict[str, Type[ComponentPort]] = {}
        self._builtin_cache: Dict[str, Type[ComponentPort]] = {}

    def _ensure_loader(self) -> Any:
        if self._loader is None:
            from ontobdc.shared.adapter.loader import ComponentLoader  # noqa: WPS433

            self._loader = ComponentLoader()
        return self._loader

    def _builtin_tile_class(self, iri: str) -> Optional[Type[ComponentPort]]:
        """Hardcoded mapping for high-priority chrome tiles so the renderer
        can bootstrap without pulling in ``ComponentLoader`` at import time.

        The standard plugin discovery path in ``ComponentLoader`` (and its
        dependency chain through shared/facade) causes a circular import
        against ``ontobdc.cli``. The tiles here are the same objects the
        loader would return, just pre-resolved for their known canonical
        IRIs. Everything else still falls back to the loader on demand.
        """
        if iri in self._builtin_cache:
            return self._builtin_cache[iri]
        if iri == self._BUILTIN_LOGO_TILE_IRI:
            from ontobdc.cli.plugin.tile.logo import (  # noqa: WPS433
                TerminalLogoTile,
            )

            self._builtin_cache[iri] = TerminalLogoTile
            return TerminalLogoTile
        return None

    # ------------------------------------------------------------------ API

    def render(
        self,
        surface: SurfaceDefinition,
        *,
        capacity: SurfaceCapacity,
    ) -> str:
        if not surface.regions:
            return ""
        # Frame width always follows the real terminal (capacity.columns) so the
        # box occupies the full current width. surface.columns is a *declared*
        # layout constraint used only as a fallback when capacity is not
        # populated (should never happen in real usage).
        total_width: int = (
            capacity.columns
            if (capacity.columns or 0) > 4
            else (surface.columns or 80)
        )
        sorted_regions: List[RegionDefinition] = sorted(
            surface.regions,
            key=lambda r: ((r.row_start or 1), (r.column_start or 1)),
        )
        ops: List[RegionDefinition] = [
            r for r in sorted_regions if r.role == "OperationRegion"
        ]
        pinned: List[RegionDefinition] = [
            r for r in sorted_regions if r.role == "PinnedRegion"
        ]
        content_bands: List[RegionDefinition] = [
            r for r in sorted_regions if r.role != "OperationRegion" and r.role != "PinnedRegion"
        ]

        ops_rendered: List[Tuple[RegionDefinition, List[str]]] = []
        for region in ops:
            for placement in sorted(region.placements, key=lambda p: p.order):
                lines = self._render_tile_lines(
                    placement,
                    region=region,
                    tile_width=(region.column_span or max(10, total_width // 4)),
                    tile_height=(region.row_span or 1),
                    capacity=capacity,
                )
                ops_rendered.append((region, lines))

        pinned_rendered: List[Tuple[RegionDefinition, List[str]]] = []
        for region in pinned:
            for placement in sorted(region.placements, key=lambda p: p.order):
                lines = self._render_tile_lines(
                    placement,
                    region=region,
                    tile_width=(region.column_span or max(10, total_width // 4)),
                    tile_height=(region.row_span or 1),
                    capacity=capacity,
                )
                pinned_rendered.append((region, lines))

        content_lines: List[str] = []
        for region in content_bands:
            rendered_region: List[str] = self._render_content_region(
                region, capacity=capacity, total_width=total_width
            )
            if rendered_region:
                if content_lines:
                    content_lines.append("")
                content_lines.extend(rendered_region)

        return self._assemble_frame(
            total_width=total_width,
            operation_tiles=ops_rendered,
            content_lines=content_lines,
            pinned_tiles=pinned_rendered,
        )

    # --------------------------------------------------------------- default

    @classmethod
    def default_logo_only_surface(cls) -> SurfaceDefinition:
        """Mirror the HTML default surface on the terminal side:

        * **OperationRegion (row 1, full terminal width)** — logo tile placed
          as the first cutout on the top border ("abre o buraco na linha").
        * **ContentRegion (row 2..N-1, full terminal width)** — empty
          placeholder body for the actual command output.
        * **PinnedRegion (row N, full terminal width)** — empty chrome band
          at the bottom border, ready for pinned tiles to open their cutouts.

        ``column_span`` is intentionally left as ``None`` so the render loop
        uses the real terminal columns returned by
        ``shutil.get_terminal_size()``.  Hard-coding 80 here used to clamp
        the body layout (and every inner table) to 76 visible columns even
        when the terminal was 300+ columns wide — that was the root cause
        of "a tabela não ocupa toda a largura do box" when the renderer
        correctly locked table width to the narrow region allocation.
        """
        logo_iri = "http://datacenter.app.br/ontology/ontobdc/domain/view.ttl#LogoTile"
        return SurfaceDefinition(
            iri="urn:ontobdc:terminal:surface:logo-only",
            columns=80,
            rows=10,
            is_default_layout=True,
            layout_priority=0,
            min_available_columns=20,
            min_available_rows=5,
            regions=[
                RegionDefinition(
                    iri="urn:ontobdc:terminal:region:operation",
                    role="OperationRegion",
                    row_start=1,
                    column_start=1,
                    row_span=1,
                    column_span=None,
                    placements=[
                        ComponentPlacementDefinition(
                            iri="urn:ontobdc:terminal:placement:logo",
                            component_iri=logo_iri,
                            component_type_iri=logo_iri,
                            alignment="start",
                            order=0,
                        ),
                    ],
                ),
                RegionDefinition(
                    iri="urn:ontobdc:terminal:region:content",
                    role="ContentRegion",
                    row_start=2,
                    column_start=1,
                    row_span=8,
                    column_span=None,
                    placements=[],
                    scrollable=True,
                ),
                RegionDefinition(
                    iri="urn:ontobdc:terminal:region:pinned",
                    role="PinnedRegion",
                    row_start=10,
                    column_start=1,
                    row_span=1,
                    column_span=None,
                    placements=[],
                ),
            ],
        )

    @classmethod
    def with_content_surface(
        cls,
        body_markdown: str,
        *,
        theme: str = "ontobdc",
        capacity: Optional[SurfaceCapacity] = None,
        operation_tile_iri: Optional[str] = None,
        operation_tile: Optional[Any] = None,
    ) -> str:
        """Helper used by the CLI render path: wrap a markdown body string
        with the default logo-only Surface (operation=logo cutout,
        pinned=empty, content=body).

        Callers can optionally override the default builtin OntoBDC logo tile
        in the ``OperationRegion`` by passing either:

        * ``operation_tile_iri`` (a ``component_type_iri`` override that the
          usual ``_resolve_tile`` lookup will use the dynamic registry for);
          or
        * ``operation_tile`` (a ready-made ``TerminalTileRenderable``
          instance that will be registered in the dynamic tile registry
          under a synthetic internal IRI so branding can be completely
          plugged without having to touch the renderer's component loader).

        This is how consumers that reuse the shared renderer (e.g. the
        InfoBIM companion CLI) plug their own brand tile in place of the
        default ``>_ OntoBDC`` logo without needing to re-implement surface
        assembly or frame drawing.
        """
        surface: SurfaceDefinition = cls.default_logo_only_surface()
        # --- OperationRegion branding swap ------------------------------
        ops_regions: List[RegionDefinition] = [
            r for r in surface.regions if r.role == "OperationRegion"
        ]
        tiles: Dict[str, TerminalTileRenderable] = {}
        if operation_tile is not None:
            operation_tile_iri = cls._OPERATION_OVERRIDE_TILE_IRI
            tiles[operation_tile_iri] = operation_tile
        if operation_tile_iri is not None:
            for region in ops_regions:
                for placement in region.placements:
                    placement.component_iri = operation_tile_iri
                    placement.component_type_iri = operation_tile_iri
        # --- body tile ---------------------------------------------------
        for region in surface.regions:
            if region.role == "ContentRegion":
                region.placements = [
                    ComponentPlacementDefinition(
                        iri="urn:ontobdc:terminal:placement:body",
                        component_iri=cls._BODY_TILE_IRI,
                        component_type_iri=cls._BODY_TILE_IRI,
                        alignment="start",
                        order=0,
                    ),
                ]
                break
        if capacity is None:
            capacity = cls._default_capacity()
        tiles[cls._BODY_TILE_IRI] = MarkdownBodyTile(
            markdown=body_markdown,
            theme=theme,
        )
        # cls, not the base class by name: called on a subclass (see
        # BorderlessTerminalSurfaceRenderer), this must build one of that
        # subclass, or its own override of _assemble_frame would never run.
        renderer = cls(theme=theme, tiles=tiles)
        return renderer.render(surface, capacity=capacity)

    @classmethod
    def select_and_render(
        cls,
        *,
        capacity: Optional[SurfaceCapacity] = None,
        candidates: Optional[List[SurfaceDefinition]] = None,
        renderer: Optional["TerminalSurfaceRenderer"] = None,
        body_markdown: Optional[str] = None,
        operation_tile: Optional[Any] = None,
    ) -> str:
        if capacity is None:
            capacity = cls._default_capacity()
        if candidates is None:
            candidates = [cls.default_logo_only_surface()]
        surface: Optional[SurfaceDefinition] = (
            DefaultSurfaceLayoutSelector.select_default_layout(capacity, candidates)
        )
        if surface is None:
            surface = cls.default_logo_only_surface()
        active_renderer: TerminalSurfaceRenderer = renderer or cls()
        if body_markdown is not None:
            return cls.with_content_surface(
                body_markdown,
                theme=active_renderer._theme_key,
                capacity=capacity,
                operation_tile=operation_tile,
            )
        return active_renderer.render(surface, capacity=capacity)

    # ------------------------------------------------------------ internals

    @staticmethod
    def _default_capacity() -> SurfaceCapacity:
        import shutil

        cols, lines = shutil.get_terminal_size(fallback=(80, 24))
        return SurfaceCapacity(columns=cols, rows=lines)

    def _render_tile_lines(
        self,
        placement: ComponentPlacementDefinition,
        *,
        region: RegionDefinition,
        tile_width: int,
        tile_height: int,
        capacity: SurfaceCapacity,
    ) -> List[str]:
        tile: Optional[TerminalTileRenderable] = self._resolve_tile(placement)
        if tile is None:
            return [""]
        cols: int = max(2, tile_width - 2)
        rows: int = max(1, tile_height)
        rendered: str = tile.render(
            columns=cols,
            rows=rows,
            context={"color": self._color, "theme": self._theme_key},
        )
        return rendered.splitlines() or [""]

    def _render_content_region(
        self,
        region: RegionDefinition,
        *,
        capacity: SurfaceCapacity,
        total_width: int,
    ) -> List[str]:
        if region.role == "PresentationRegion":
            title: str = self._region_title(region)
            width: int = region.column_span or max(20, total_width - 2)
            content_lines: List[str] = self._render_placements_body(
                region, width=width, capacity=capacity, total_width=total_width
            )
            return self._frame_inner_panel(title=title, lines=content_lines, width=width, total_width=total_width)
        content_lines = self._render_placements_body(
            region,
            width=(region.column_span or max(20, total_width - 2)),
            capacity=capacity,
            total_width=total_width,
        )
        return content_lines

    def _render_placements_body(
        self,
        region: RegionDefinition,
        *,
        width: int,
        capacity: SurfaceCapacity,
        total_width: int,
    ) -> List[str]:
        _ = capacity
        inner_width: int = max(2, min(width, total_width) - 4)
        lines: List[str] = []
        for placement in sorted(region.placements, key=lambda p: p.order):
            tile = self._resolve_tile(placement)
            if tile is None:
                continue
            rendered = tile.render(
                columns=inner_width,
                rows=max(1, (region.row_span or 10)),
                context={"color": self._color, "theme": self._theme_key},
            )
            lines.extend(rendered.splitlines() or [""])
        return lines or [""]

    def _resolve_tile(
        self,
        placement: ComponentPlacementDefinition,
    ) -> Optional[TerminalTileRenderable]:
        tile_class: Optional[str] = placement.component_type_iri
        if not tile_class:
            return None
        if tile_class in self._tiles:
            return self._tiles[tile_class]
        if tile_class in self._tile_cache:
            component_cls: Any = self._tile_cache[tile_class]
            if callable(component_cls) and isinstance(component_cls, type):
                try:
                    return component_cls()
                except Exception:
                    return None
            return component_cls
        builtin_cls: Optional[Type[ComponentPort]] = self._builtin_tile_class(tile_class)
        if builtin_cls is not None and issubclass(builtin_cls, TerminalTileRenderable):
            self._tile_cache[tile_class] = builtin_cls
            try:
                return builtin_cls()
            except Exception:
                return None
        loader: Any = self._ensure_loader()
        matches: List[Any] = loader.match_tile_class(tile_class)
        if not matches:
            return None
        terminal_impl = next(
            (c for c in matches if issubclass(c, TerminalTileRenderable)),
            matches[0],
        )
        self._tile_cache[tile_class] = terminal_impl
        if not issubclass(terminal_impl, TerminalTileRenderable):
            return None
        try:
            return terminal_impl()
        except Exception:
            return None

    # -------------------------------------------------------- frame assembly

    def _assemble_frame(
        self,
        *,
        total_width: int,
        operation_tiles: List[Tuple[RegionDefinition, List[str]]],
        content_lines: List[str],
        pinned_tiles: List[Tuple[RegionDefinition, List[str]]],
    ) -> str:
        """Frame the surface in a Rich rounded panel.

        A tile of the operation region (the logo) is the title of the panel,
        set into its top border, and a tile of the pinned region is its
        subtitle, set into its bottom border. A tile of more than one line
        cannot be a title, so its lines stay in the panel, above the content
        for the operation region and below it for the pinned region.
        """
        title: Optional[Text] = None
        above: List[str] = []
        for _region, tile_lines in operation_tiles:
            if len(tile_lines) == 1 and title is None:
                title = self._chrome_text(tile_lines[0])
            else:
                above.extend(tile_lines)

        subtitle: Optional[Text] = None
        below: List[str] = []
        for _region, tile_lines in pinned_tiles:
            if len(tile_lines) == 1 and subtitle is None:
                subtitle = self._chrome_text(tile_lines[0])
            else:
                below.extend(tile_lines)

        rows: List[str] = list(above)
        if operation_tiles:
            # One empty line under the operation chrome so the content does
            # not feel glued to the logo.
            rows.append("")
        rows.extend(content_lines or [""])
        rows.extend(below)

        body: Text = Text("\n").join(Text.from_ansi(row) for row in rows)
        body.no_wrap = True
        body.overflow = "crop"

        panel: Panel = Panel(
            body,
            title=title,
            title_align="left",
            subtitle=subtitle,
            subtitle_align="left",
            box=rich_box.ROUNDED,
            border_style=self._border_style(),
            padding=(0, 1),
            width=total_width,
        )
        buffer: StringIO = StringIO()
        console: Console = Console(
            file=buffer,
            width=total_width,
            force_terminal=self._color,
            color_system="truecolor" if self._color else None,
            legacy_windows=False,
        )
        console.print(panel, end="")

        return f"\n{buffer.getvalue()}\n\n"

    @staticmethod
    def _chrome_text(line: str) -> Text:
        """A tile line set into the border, in its own colours.

        Rich paints a title in the colour of the border unless the text says
        otherwise, so the parts of the tile that carry no colour (the "Onto"
        of the logo) are given the terminal's own foreground, as the tile
        means them, and the parts that do carry one keep it.
        """
        text: Text = Text.from_ansi(line.strip())
        text.stylize_before(Style(color=Color.default()))

        return text

    def _border_style(self) -> Style:
        """The colour of the frame in the theme of the surface."""
        if not self._color:
            return Style()
        r, g, b = self._PALETTE[self._theme_key]
        return Style(color=Color.from_rgb(r, g, b))

    # ---------------------------------------------------- title / small misc

    def _region_title(self, region: RegionDefinition) -> str:
        role: RegionRole = region.role
        if role == "PresentationRegion":
            return "OntoBDC"
        if role == "PinnedRegion":
            return "Pinned"
        if role == "OperationRegion":
            return "Operations"
        if role == "ContentRegion":
            return "Content"
        return role

    def _frame_inner_panel(
        self, *, title: str, lines: List[str], width: int, total_width: int
    ) -> List[str]:
        """The lines of a Rich rounded panel, titled in its top border, centered in the frame."""
        panel_width: int = max(6, min(width, total_width - 4))
        body: Text = Text("\n").join(Text.from_ansi(row) for row in lines or [""])
        body.no_wrap = True
        body.overflow = "crop"
        panel: Panel = Panel(
            body,
            title=Text(title),
            title_align="left",
            box=rich_box.ROUNDED,
            border_style=self._border_style(),
            padding=(0, 1),
            width=panel_width,
        )
        buffer: StringIO = StringIO()
        Console(
            file=buffer,
            width=panel_width,
            force_terminal=self._color,
            color_system="truecolor" if self._color else None,
            legacy_windows=False,
        ).print(panel, end="")

        return [self._center_to_inner(row, total_width) for row in buffer.getvalue().splitlines()]

    def _center_to_inner(self, line: str, total_width: int) -> str:
        inner = max(2, total_width - 2)
        vis = self._visible_length(line)
        if vis >= inner:
            return line
        left = (inner - vis) // 2
        right = inner - vis - left
        return " " * left + line + " " * right

    @classmethod
    def _visible_length(cls, value: str) -> int:
        # Wide/emoji-aware: a naive ``len()`` under-counts glyphs like the
        # folder/file icons TreeWidget uses (they occupy 2 terminal columns
        # but are 1 Python codepoint), which made this shared measurer used
        # by the outer box assembly (_frame_inner_panel, _center_to_inner,
        # …) think such lines were shorter than they really are and pad
        # them with extra trailing spaces — pushing the real terminal past
        # its column count and causing it to soft-wrap the line, which
        # looked like a stray blank line breaking the tree's guides.
        return TerminalTextMetrics.visible_width(value)


class BorderlessTerminalSurfaceRenderer(TerminalSurfaceRenderer):
    """Render the same tiles ``TerminalSurfaceRenderer`` does, without the
    outer box frame.

    ``_default_capacity`` falls back to a guessed 80 columns whenever the
    caller has no real TTY to query (``shutil.get_terminal_size``'s own
    fallback) -- a pipe to a subprocess, for instance. The box frame only
    lines up when that guess matches the surface it is actually displayed
    on; a caller whose real width is unknown and possibly much narrower
    (an embedded terminal panel in a browser tab, say) gets a frame whose
    corners and side rules do not land where the display wraps its lines,
    which reads as broken far more than plain, unframed text ever does.

    Every tile still renders exactly as it does in the framed surface —
    same colors, same content, same resolution — only the final
    box-drawing step is skipped, so this is a straight subclass rather
    than a second renderer built from scratch.
    """

    def _assemble_frame(
        self,
        *,
        total_width: int,
        operation_tiles: List[Tuple[RegionDefinition, List[str]]],
        content_lines: List[str],
        pinned_tiles: List[Tuple[RegionDefinition, List[str]]],
    ) -> str:
        _ = total_width
        lines: List[str] = []
        for _region, tile_lines in operation_tiles:
            lines.extend(tile_lines)
        if operation_tiles:
            # The framed surface gives the operation chrome (the logo) its
            # own blank body line before the content starts; this keeps
            # that same breathing room instead of running content flush
            # against the brand line.
            lines.append("")
        lines.extend(content_lines)
        for _region, tile_lines in pinned_tiles:
            lines.extend(tile_lines)
        return "\n" + "\n".join(lines) + "\n\n"

