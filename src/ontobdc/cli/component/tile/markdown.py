import re
import textwrap
from io import StringIO
from typing import Any, ClassVar, Dict, FrozenSet, List, Optional, Pattern, Tuple

from rich import box as rich_box
from rich.color import Color
from rich.console import Console
from rich.style import Style
from rich.table import Table
from rich.text import Text

from ontobdc.shared.adapter.terminal_text import TerminalTextMetrics
from ontobdc.shared.adapter.terminal_color import TerminalColor
from ontobdc.shared.adapter.surface.palette import SurfacePalette
from ontobdc.shared.domain.port.component import TerminalTileRenderable


class MarkdownBodyTile(TerminalTileRenderable):
    """
    Terminal tile that renders a markdown body inside a surface region.

    The tile owns the markdown it renders and the theme it paints with, so
    it needs no back-reference to the renderer that frames it.
    """
    _HEADING_RE: ClassVar[Pattern[str]] = re.compile(
        r"^(?P<prefix>.*?)(?<!\\)(#{1,6})\s+(.*)$"
    )
    # "\u2022" is matched alongside the plain markdown markers because
    # TextWidget.render() already converts "- item" lines into "\u2022 item"
    # before handing its output back through this same markdown pipeline.
    # Without it, those already-bulleted lines would be unrecognised, plain
    # paragraph text and would get merged onto a single line by the
    # paragraph flusher below.
    _BULLET_RE: ClassVar[Pattern[str]] = re.compile(r"^(\s*)[-*+\u2022]\s+(.*)$")
    _BULLET_LABEL_RE: ClassVar[Pattern[str]] = re.compile(r"^([A-Z][A-Z0-9 _-]*):\s(.*)$")
    _BOLD_RE: ClassVar[Pattern[str]] = re.compile(r"\*\*(.+?)\*\*")
    _CODE_RE: ClassVar[Pattern[str]] = re.compile(r"`([^`]+)`")
    _TABLE_DIVIDER_RE: ClassVar[Pattern[str]] = re.compile(
        r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$"
    )

    # A body cell whose entire text is one of these status words is tinted
    # so a pass/fail column reads at a glance.
    _STATUS_CELL_COLORS: ClassVar[Dict[str, str]] = {
        "pass": TerminalColor.GREEN,
        "passed": TerminalColor.GREEN,
        "ok": TerminalColor.GREEN,
        "healthy": TerminalColor.GREEN,
        "success": TerminalColor.GREEN,
        "fail": TerminalColor.RED,
        "failed": TerminalColor.RED,
        "error": TerminalColor.RED,
        "unhealthy": TerminalColor.RED,
    }
    # A "LABEL: value" bullet whose label is one of these renders its value
    # dimmed: it is a machine reference, not something read word by word.
    _DIM_VALUE_BULLET_LABELS: ClassVar[FrozenSet[str]] = frozenset({"URI", "IRI", "URN"})

    def __init__(self, markdown: str, theme: str = SurfacePalette.DEFAULT_THEME) -> None:
        self.markdown: str = markdown
        self._theme_key: str = SurfacePalette.normalize(theme)

    def _palette_header_rgb(self) -> Tuple[int, int, int]:
        return SurfacePalette.rgb_for(self._theme_key)

    def render(
        self,
        *,
        columns: int,
        rows: int,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        return "\n".join(self.render_wrapped(columns))

    def render_wrapped(self, width: int) -> List[str]:
        width = max(width, 10)
        lines: List[str] = []
        paragraph: List[str] = []
        table_lines: List[str] = []
        code_lines: List[str] = []
        graph_verbatim_lines: List[str] = []
        inside_code = False
        inside_table = False

        def flush_paragraph() -> None:
            if not paragraph:
                return
            text = " ".join(line.strip() for line in paragraph).strip()
            paragraph.clear()
            if not text:
                return
            text = self._BOLD_RE.sub(lambda m: self._bold(m.group(1)), text)
            text = self._CODE_RE.sub(lambda m: self._inline_code(m.group(1)), text)
            lines.extend(
                textwrap.wrap(text, width=width, break_long_words=False, break_on_hyphens=False) or [""]
            )

        def flush_table() -> None:
            if not table_lines:
                return
            rendered = self._render_table(table_lines, width)
            lines.extend(rendered)
            table_lines.clear()

        def flush_code() -> None:
            if not code_lines:
                return
            for line in code_lines:
                lines.append(line)
            code_lines.clear()

        def flush_graph_verbatim() -> None:
            """Flush a collected verbatim (GraphWidget / prefixed-space) block.

            A verbatim block is defined as a sequence of consecutive lines that
            either start with ``" "`` (one leading space) or are empty,
            interspersed with ``### Graph`` style headings that we keep.  It
            is rendered *as-is* and every produced line is left-justified to
            exactly ``width`` visible characters so the outer frame padding
            never looks "descacetado".  Crucially we do NOT run the paragraph
            textwrap on these lines because they may contain box-drawing glyphs
            (┌ ─ │ > ┐ etc.) and alignment that wraps would destroy.  This is
            used by the GraphWidget section of ``ontobdc context --graph``.
            """
            if not graph_verbatim_lines:
                return
            for raw_v in graph_verbatim_lines:
                if not raw_v.strip():
                    lines.append(" " * width)
                    continue
                # If raw_v has one leading space (GraphWidget convention),
                # strip that; caller adds frame inner breathing.
                cleaned: str = raw_v[1:] if raw_v.startswith(" ") else raw_v
                vis: int = TerminalTextMetrics.width_of(TerminalColor.ANSI_ESCAPE_REGEX.sub("", cleaned))
                if vis < width:
                    cleaned = cleaned + (" " * (width - vis))
                elif vis > width:
                    # Truncate glyphs on the right preserving ANSI escapes,
                    # spending 2 columns of budget per wide/emoji glyph so a
                    # double-width character never gets counted as if it
                    # only occupied one. Reuse the same walk used for
                    # _render_table sanity.
                    chars: List[str] = list(cleaned)
                    out_chars: List[str] = []
                    glyphs_remaining: int = width
                    j: int = 0
                    L: int = len(chars)
                    while j < L and glyphs_remaining > 0:
                        if chars[j] == TerminalColor.CSI[0] and "".join(chars[j:j+len(TerminalColor.CSI)]) == TerminalColor.CSI:
                            k: int = j
                            while k < L and chars[k] != "m":
                                k += 1
                            if k < L:
                                out_chars.extend(chars[j : k + 1])
                                j = k + 1
                            else:
                                j = L
                        else:
                            char_width: int = TerminalTextMetrics.character_width(chars[j])
                            if char_width > glyphs_remaining:
                                break
                            out_chars.append(chars[j])
                            glyphs_remaining -= char_width
                            j += 1
                    cleaned = "".join(out_chars)
                lines.append(cleaned)
            graph_verbatim_lines.clear()

        for raw in self.markdown.splitlines():
            stripped = raw.strip()
            if stripped.startswith("```"):
                inside_table = False
                flush_paragraph()
                flush_table()
                if inside_code:
                    flush_code()
                inside_code = not inside_code
                continue
            if inside_code:
                code_lines.append(raw)
                continue

            if not stripped:
                # A blank line inside an accumulating verbatim block (see
                # the "starts with exactly one leading space" branch below)
                # must be preserved *inside* that block instead of flushed
                # here as a generic paragraph separator — otherwise a
                # widget like TreeWidget that emits an intentional blank
                # row (e.g. between a "Datasets" section and the next
                # top-level branch) loses it, because this check used to
                # run unconditionally before the verbatim-aware one further
                # below ever got a chance to see it.
                if graph_verbatim_lines:
                    graph_verbatim_lines.append("")
                elif raw:
                    flush_paragraph()
                    flush_table()
                    inside_table = False
                    lines.append(" ")
                else:
                    flush_paragraph()
                    flush_table()
                    flush_graph_verbatim()
                    inside_table = False
                    lines.append("")
                continue

            heading_match = self._HEADING_RE.match(raw)
            if heading_match:
                flush_paragraph()
                flush_table()
                flush_graph_verbatim()
                inside_table = False
                prefix: str = heading_match.group("prefix") or ""
                level = len(heading_match.group(2))
                text = self._strip_inline(heading_match.group(3).strip())
                hr, hg, hb = SurfacePalette.rgb_for(self._theme_key)
                if level <= 1:
                    heading_body: str = text.upper()
                    styled_heading: str = (
                        f"{TerminalColor.BOLD}{TerminalColor.rgb_fg_bold(hr, hg, hb)}{heading_body}{TerminalColor.RESET}"
                    )
                elif level == 2:
                    heading_body = text.upper()
                    styled_pipe: str = f"{TerminalColor.rgb_bg(hr, hg, hb)} {TerminalColor.RESET} "
                    styled_heading = (
                        f"{styled_pipe}{TerminalColor.BOLD}{TerminalColor.rgb_fg_bold(hr, hg, hb)}{heading_body}{TerminalColor.RESET}"
                    )
                elif level == 3:
                    heading_body = text
                    styled_pipe = f"{TerminalColor.rgb_bg(hr, hg, hb)} {TerminalColor.RESET} "
                    styled_heading = (
                        f"  {styled_pipe}{TerminalColor.BOLD}{TerminalColor.rgb_fg_bold(hr, hg, hb)}{heading_body}{TerminalColor.RESET}"
                    )
                else:
                    # level >= 4 → per-record card title (e.g. the DETAILS
                    # section). Same indent as level 3, but a colored "_"
                    # marker instead of a solid background block — a filled
                    # square per card reads noisy when there are many rows.
                    heading_body = text
                    styled_marker = f"{TerminalColor.rgb_fg(hr, hg, hb)}_{TerminalColor.RESET} "
                    styled_heading = (
                        f"  {styled_marker}{TerminalColor.BOLD}{TerminalColor.rgb_fg_bold(hr, hg, hb)}{heading_body}{TerminalColor.RESET}"
                    )
                lines.append(f"{prefix}{styled_heading}")
                lines.append("")
                continue

            # Detail line: a raw line prefixed with a literal tab is a
            # dimmed, indented sub-line attached to the bullet/paragraph
            # above it (e.g. the "Example: ..." line under a "Commands"
            # entry -- see ``CommandResponseRenderer.response_to_markdown`` in ``cli/__init__.py``).
            # It is flushed on its own, never merged into a paragraph, and
            # never mistaken for a markdown table header even if its text
            # contains "|" (a joined usage example). Tab is otherwise unused
            # by any markdown this renderer produces, so this cannot collide
            # with heading/bullet/table detection above.
            if raw.startswith("\t"):
                flush_paragraph()
                flush_graph_verbatim()
                detail_text: str = raw[1:]
                detail_indent: str = "  "
                available: int = max(1, width - len(detail_indent))
                visible: int = TerminalTextMetrics.width_of(TerminalColor.ANSI_ESCAPE_REGEX.sub("", detail_text))
                if visible > available:
                    detail_text = TerminalTextMetrics.truncate_visible(
                        detail_text, available
                    )
                lines.append(f"{detail_indent}{detail_text}")
                continue

            bullet_match = self._BULLET_RE.match(raw)
            if bullet_match and not inside_table:
                flush_paragraph()
                flush_graph_verbatim()
                indent = len(bullet_match.group(1)) // 2
                bullet_text = self._strip_inline(bullet_match.group(2).strip())
                indent_str = "  " * indent

                # "LABEL: value" bullets (e.g. the DETAILS cards) get their
                # bullet glyph and label styled in the theme accent color,
                # matching the table headers; the value stays plain. Bullets
                # that don't follow that shape render exactly as before.
                br, bg_, bb = self._palette_header_rgb()
                label_match = self._BULLET_LABEL_RE.match(bullet_text)
                label_prefix: str = ""
                body_text: str = bullet_text
                dim_value: bool = False
                if label_match:
                    label_prefix = f"{label_match.group(1)}: "
                    body_text = label_match.group(2)
                    dim_value = (
                        label_match.group(1).upper()
                        in self._DIM_VALUE_BULLET_LABELS
                    )

                bullet_w = max(1, width - len(indent_str) - 2 - len(label_prefix))
                wrapped = textwrap.wrap(body_text, width=bullet_w) or [""]
                if dim_value:
                    wrapped = [f"{TerminalColor.GRAY}{piece}{TerminalColor.RESET}" for piece in wrapped]

                styled_bullet: str = f"{TerminalColor.rgb_fg_bold(br, bg_, bb)}•{TerminalColor.RESET}"
                styled_label: str = (
                    f"{TerminalColor.BOLD}{TerminalColor.rgb_fg_bold(br, bg_, bb)}{label_prefix}{TerminalColor.RESET}"
                    if label_prefix
                    else ""
                )
                continuation_indent: str = " " * len(label_prefix)

                lines.append(f"{indent_str}{styled_bullet} {styled_label}{wrapped[0]}")
                for extra in wrapped[1:]:
                    lines.append(f"{indent_str}  {continuation_indent}{extra}")
                continue

            if self._TABLE_DIVIDER_RE.match(stripped) or (inside_table and "|" in stripped):
                inside_table = True
                flush_graph_verbatim()
                table_lines.append(raw)
                continue

            if "|" in stripped and self._looks_like_table_header(stripped, width):
                inside_table = True
                flush_paragraph()
                flush_graph_verbatim()
                table_lines.append(raw)
                continue

            # Verbatim / graph block: raw line starts with exactly one leading
            # space AND is not a fenced code marker (already handled above).
            # This is the GraphWidget convention in CommandResponseRenderer.response_to_markdown.
            if raw.startswith(" ") and not raw.startswith("  "):
                flush_paragraph()
                flush_table()
                inside_table = False
                graph_verbatim_lines.append(raw)
                continue

            inside_table = False
            flush_graph_verbatim()
            paragraph.append(raw)

        flush_paragraph()
        flush_table()
        flush_graph_verbatim()
        if inside_code:
            flush_code()
        return self._collapse(lines)

    def _render_table(self, raw_table: List[str], width: int) -> List[str]:
        headers: List[str] = []
        rows: List[List[str]] = []
        for line in raw_table:
            if self._TABLE_DIVIDER_RE.match(line.strip()):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not headers:
                headers = cells
            else:
                rows.append(cells)
        if not headers:
            return []
        col_count: int = max(
            len(headers),
            max((len(r) for r in rows), default=0),
        )
        headers = headers + [""] * (col_count - len(headers))
        normalized_rows: List[List[str]] = []
        for r in rows:
            normalized_rows.append(r + [""] * (col_count - len(r)))

        # -- geometry -----------------------------------------------------
        # No outer border → only the inner grid.
        #
        # Rendered line = [pad][cell_0][pad][V][pad][cell_1][pad][V]...[pad][cell_{n-1}][pad]
        #               │   ── outer breathing ──    │    │  inner separators  │     ── outer breathing ──│
        inner_pad: int = 1

        # --- compute natural column widths ------------------------------
        natural_widths: List[int] = [max(1, len(h)) for h in headers]
        for r in normalized_rows:
            for i, cell in enumerate(r):
                natural_widths[i] = max(natural_widths[i], max(1, len(cell)))

        # Keep only as many columns as fit the box, left to right, instead
        # of squeezing every column onto the screen. Each included column
        # gets its natural (untruncated) width — never stretched wider than
        # that just to burn up leftover space — and body text within it may
        # still wrap onto extra lines. The moment the next column would no
        # longer fit at its natural width, scanning stops and that column
        # (and any further ones) is simply left out of the table; every
        # field still appears in full under the DETAILS cards rendered
        # below (see ``CommandResponseRenderer.response_to_markdown`` in ``cli/__init__.py``), so
        # nothing is lost, only not repeated in the compact table.
        _FORCED_COL_FLOOR: int = 10
        natural_fit_idx: List[int] = []
        running_width: int = 0
        for i in range(len(headers)):
            col_count: int = len(natural_fit_idx) + 1
            trial_overhead: int = 2 * inner_pad + max(0, col_count - 1) * (1 + 2 * inner_pad)
            trial_avail: int = width - trial_overhead
            trial_total: int = running_width + natural_widths[i]
            if trial_total > trial_avail:
                break
            natural_fit_idx.append(i)
            running_width = trial_total

        if len(natural_fit_idx) >= 2 or len(natural_fit_idx) == len(headers):
            included_idx: List[int] = natural_fit_idx
            fitted: List[int] = [natural_widths[i] for i in included_idx]
        elif len(headers) >= 2:
            # Only the 1st column fit naturally, but at least 2 columns are
            # kept when 2+ are available. Rather than starving the 2nd
            # column down to an unreadable sliver (which, wrapped, could
            # balloon into dozens of near-empty lines), split the box
            # between exactly these first 2 columns proportionally to their
            # natural sizes, each floored at a still-legible width.
            overhead2: int = 2 * inner_pad + (1 + 2 * inner_pad)
            avail2: int = max(2 * _FORCED_COL_FLOOR, width - overhead2)
            w0, w1 = natural_widths[0], natural_widths[1]
            total2: int = w0 + w1
            if total2 <= avail2:
                fitted = [w0, w1]
            else:
                shrinkable0: int = max(0, w0 - _FORCED_COL_FLOOR)
                shrinkable1: int = max(0, w1 - _FORCED_COL_FLOOR)
                total_shrinkable: int = shrinkable0 + shrinkable1
                if total_shrinkable <= 0:
                    fitted = [_FORCED_COL_FLOOR, _FORCED_COL_FLOOR]
                else:
                    to_shave: int = min(total2 - avail2, total_shrinkable)
                    shave0: int = round(to_shave * shrinkable0 / total_shrinkable)
                    shave1: int = to_shave - shave0
                    fitted = [max(_FORCED_COL_FLOOR, w0 - shave0), max(_FORCED_COL_FLOOR, w1 - shave1)]
            included_idx = [0, 1]
        else:
            included_idx = [0]
            fitted = [natural_widths[0]]

        headers = [headers[i] for i in included_idx]
        normalized_rows = [[r[i] for i in included_idx] for r in normalized_rows]
        n: int = len(headers)
        col_widths: List[int] = fitted

        # The grid is a Rich table with no outer edge: a header row (UPPERCASE,
        # centered, in the header colour), one rule under it, and a thin
        # vertical between columns. Body cells are left-aligned and wrap onto
        # extra lines instead of being cut; a status word is tinted.
        hr, hg, hb = self._palette_header_rgb()
        table: Table = Table(
            box=rich_box.MINIMAL,
            show_edge=False,
            expand=True,
            padding=(0, 1),
            border_style=Style(color=Color.from_rgb(*SurfacePalette.rgb_for("neutral"))),
            header_style=Style(color=Color.from_rgb(hr, hg, hb), bold=True),
            width=width,
        )
        for index, header in enumerate(headers):
            table.add_column(
                self._strip_inline(header).upper(),
                justify="left",
                min_width=col_widths[index],
                no_wrap=False,
                overflow="fold",
                header_style=Style(color=Color.from_rgb(hr, hg, hb), bold=True),
            )
        for row in normalized_rows:
            cells: List[Text] = []
            for cell in row:
                plain: str = self._strip_inline(cell)
                status: Optional[str] = self._STATUS_CELL_COLORS.get(plain.strip().lower())
                cells.append(Text.from_ansi(f"{status}{plain}{TerminalColor.RESET}") if status else Text(plain))
            table.add_row(*cells)

        buffer: StringIO = StringIO()
        Console(
            file=buffer,
            width=width,
            force_terminal=True,
            color_system="truecolor",
            legacy_windows=False,
        ).print(table, end="")

        return buffer.getvalue().splitlines()

    def _bold(self, text: str) -> str:
        return f"{TerminalColor.BOLD}{text}{TerminalColor.RESET}"

    def _inline_code(self, text: str) -> str:
        return f"{TerminalColor.rgb_fg(220, 220, 220)}{TerminalColor.rgb_bg(40, 40, 40)}{text}{TerminalColor.RESET}"

    def _strip_inline(self, text: str) -> str:
        return self._BOLD_RE.sub(r"\1", self._CODE_RE.sub(r"\1", text)).strip()

    @staticmethod
    def _collapse(lines: List[str]) -> List[str]:
        out: List[str] = []
        prev_blank = False
        for line in lines:
            blank = line == ""
            if blank and prev_blank:
                continue
            out.append(line)
            prev_blank = blank
        while out and out[-1] == "":
            out.pop()
        return out

    @staticmethod
    def _looks_like_table_header(stripped: str, width: int) -> bool:
        _ = width
        if "|" not in stripped:
            return False
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 2:
            return False
        return True
