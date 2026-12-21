"""Build the colorful comparison graphic in benchmarks/comparison.png with boceto.

Reads benchmarks/results.json and renders the headline benchmark chart used in
the README comparison section.
"""

from __future__ import annotations

import json
import statistics
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from boceto import render_card

BENCHMARKS_DIR = Path(__file__).resolve().parent
REPOSITORY = BENCHMARKS_DIR.parent
RESULTS_PATH = BENCHMARKS_DIR / "results.json"
OUTPUT_PATH = BENCHMARKS_DIR / "comparison.png"
FONT_PATH = "tests/data/resources/noto_sans_jp.ttf"

WIDTH = 1200
LEFT_MARGIN = 40
PANEL_WIDTH = 548
PANEL_HEIGHT = 152
PANEL_GAP = 24
ROW_GAP = 20
TOP_ROW_Y = 110
SECOND_ROW_Y = TOP_ROW_Y + PANEL_HEIGHT + ROW_GAP
THIRD_ROW_Y = SECOND_ROW_Y + PANEL_HEIGHT + ROW_GAP
SAFETY_PANEL_Y = THIRD_ROW_Y + PANEL_HEIGHT + ROW_GAP
SAFETY_PANEL_HEIGHT = 336
HEIGHT = SAFETY_PANEL_Y + SAFETY_PANEL_HEIGHT + 28
FULL_WIDTH = WIDTH - 2 * LEFT_MARGIN

BACKGROUND = "#10141f"
PANEL_BG = "#151d28"
PANEL_OUTLINE = "#394a50"
GRID_COLOR = "#394a50"
TRACK_COLOR = "#090a14"
GOLD = "#fbb954"
GOLD_FAINT = "#fbb95447"
CYAN = "#8fd3ff"
CYAN_LIGHT = "#8fd3ff"
TEXT = "#ebede9"
MUTED = "#a8b5b2"
DIM_TEXT = "#819796"
GREEN = "#91db69"
GREEN_CELL = "#23906330"
WARNING = "#f04f78"
WARNING_CELL = "#831c5d33"
INACTIVE_CELL = "#10141f"
INSTALL_BOCETO_MB = 16.2
INSTALL_HTML_MB = 436.4


def format_number(value: float, decimals: int = 0) -> str:
    """Format a number with round-half-up and optional thousands separators."""
    quantum = Decimal(1).scaleb(-decimals)
    rounded = Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)
    return f"{rounded:,.{decimals}f}"


def text_element(
    value: str,
    x: int,
    y: int,
    size: int,
    weight: str,
    color: str,
    anchor: str | None = None,
) -> dict[str, Any]:
    """Return a boceto text element."""
    fields: dict[str, Any] = {
        "type": "text",
        "text": value,
        "font_path": FONT_PATH,
        "font_variant": weight,
        "font_size": size,
        "color": color,
        "position": [x, y],
    }
    if anchor:
        fields["anchor"] = anchor
    return fields


def rectangle(
    x: int,
    y: int,
    width: int,
    height: int,
    color: Any,
    corner_radius: int | None = None,
    outline_color: str | None = None,
) -> dict[str, Any]:
    """Return a boceto rectangle element."""
    fields: dict[str, Any] = {
        "type": "rectangle",
        "size": [width, height],
        "position": [x, y],
        "color": color,
    }
    if corner_radius is not None:
        fields["corner_radius"] = corner_radius
    if outline_color is not None:
        fields["outline_color"] = outline_color
        fields["outline_width"] = 1
    return fields


def html_css_row_label(elements: list[dict[str, Any]], x: int, top: int) -> None:
    """Append the tight two-line HTML + CSS / Playwright (Chromium) row label."""
    elements.append(text_element("HTML + CSS", x + 24, top - 4, 10, "SemiBold", CYAN))
    elements.append(
        text_element("Playwright (Chromium)", x + 24, top + 9, 9, "Medium", CYAN_LIGHT)
    )


def metric_panel(
    elements: list[dict[str, Any]],
    x: int,
    y: int,
    title: str,
    badge: str,
    rows: list[tuple[str, str, float]],
    accent: str = GREEN,
    note: str | None = None,
) -> None:
    """Append one metric panel with two horizontal bars."""
    elements.append(
        rectangle(x, y, PANEL_WIDTH, PANEL_HEIGHT, PANEL_BG, 18, PANEL_OUTLINE)
    )
    elements.append(text_element(title, x + 24, y + 18, 16, "Bold", TEXT))
    elements.append(
        text_element(
            badge, x + PANEL_WIDTH - 24, y + 18, 13, "Bold", accent, "top-right"
        )
    )

    track_left = x + 154
    track_width = 264
    bar_top_offsets = [55, 97]
    for index, (label, value, fraction) in enumerate(rows):
        top = y + bar_top_offsets[index]
        fill_width = max(24, round(track_width * fraction))
        if index == 0:
            elements.append(text_element(label, x + 24, top + 3, 13, "Bold", GOLD))
        else:
            html_css_row_label(elements, x, top)
        elements.append(rectangle(track_left, top, track_width, 24, TRACK_COLOR, 12))
        if index == 0:
            elements.append(rectangle(track_left, top, fill_width, 24, GOLD, 12))
        else:
            elements.append(rectangle(track_left, top, fill_width, 24, CYAN, 12))
        elements.append(
            text_element(
                value, x + PANEL_WIDTH - 24, top + 3, 13, "Bold", TEXT, "top-right"
            )
        )
    if note:
        elements.append(text_element(note, x + 24, y + 130, 10, "Medium", MUTED))


def token_panel(
    elements: list[dict[str, Any]],
    x: int,
    y: int,
    boceto_raw: int,
    boceto_with_skill: int,
    html_tokens: int,
    skill_tokens: int,
) -> None:
    """Append the AI-token panel with a stacked boceto bar."""
    elements.append(
        rectangle(x, y, PANEL_WIDTH, PANEL_HEIGHT, PANEL_BG, 18, PANEL_OUTLINE)
    )
    elements.append(
        text_element("AI tokens · 10 designs", x + 24, y + 18, 16, "Bold", TEXT)
    )
    savings = format_number((1 - boceto_with_skill / html_tokens) * 100, 0)
    elements.append(
        text_element(
            f"{savings}% fewer tokens",
            x + PANEL_WIDTH - 24,
            y + 18,
            13,
            "Bold",
            GREEN,
            "top-right",
        )
    )

    track_left = x + 154
    track_width = 264
    maximum = max(boceto_with_skill, html_tokens)
    first_top = y + 55
    second_top = y + 97

    elements.append(text_element("boceto", x + 24, first_top + 3, 13, "Bold", GOLD))
    elements.append(rectangle(track_left, first_top, track_width, 24, TRACK_COLOR, 12))
    total_width = max(24, round(track_width * boceto_with_skill / maximum))
    elements.append(rectangle(track_left, first_top, total_width, 24, GOLD_FAINT, 12))
    raw_width = max(24, round(track_width * boceto_raw / maximum))
    elements.append(rectangle(track_left, first_top, raw_width, 24, GOLD, 12))
    elements.append(
        text_element(
            f"{format_number(boceto_raw)} / {format_number(boceto_with_skill)}",
            x + PANEL_WIDTH - 24,
            first_top + 2,
            12,
            "Bold",
            TEXT,
            "top-right",
        )
    )

    html_css_row_label(elements, x, second_top)
    elements.append(rectangle(track_left, second_top, track_width, 24, TRACK_COLOR, 12))
    html_width = max(24, round(track_width * html_tokens / maximum))
    elements.append(rectangle(track_left, second_top, html_width, 24, CYAN, 12))
    elements.append(
        text_element(
            format_number(html_tokens),
            x + PANEL_WIDTH - 24,
            second_top + 3,
            13,
            "Bold",
            TEXT,
            "top-right",
        )
    )
    elements.append(
        text_element(
            f"Light gold adds SKILL.md once ({skill_tokens:,} tokens)",
            x + 24,
            y + 130,
            10,
            "Medium",
            MUTED,
        )
    )


def safety_bullet(
    elements: list[dict[str, Any]],
    x: int,
    y: int,
    symbol: str,
    color: str,
    text: str,
) -> None:
    """Append one small-symbol bullet line."""
    elements.append(text_element(symbol, x, y, 12, "Bold", color))
    elements.append(text_element(text, x + 18, y, 12, "Medium", TEXT))


def safety_section(elements: list[dict[str, Any]]) -> None:
    """Append the safety and interactivity comparison table."""
    y = SAFETY_PANEL_Y
    elements.append(
        rectangle(
            LEFT_MARGIN, y, FULL_WIDTH, SAFETY_PANEL_HEIGHT, PANEL_BG, 18, PANEL_OUTLINE
        )
    )
    elements.append(
        text_element(
            "Safety & Interactivity", LEFT_MARGIN + 24, y + 16, 16, "Bold", TEXT
        )
    )

    label_x = LEFT_MARGIN + 24
    header_y = y + 64
    divider_y = y + 96
    grid_left = label_x
    grid_right = label_x + FULL_WIDTH - 48
    grid_top = y + 56
    grid_bottom = y + 320
    grid_color = GRID_COLOR
    first_divider_x = 242
    second_divider_x = 693
    row_divider_y = y + 212

    first_cell_x = first_divider_x + 1
    first_cell_width = second_divider_x - first_cell_x
    second_cell_x = second_divider_x + 1
    second_cell_width = grid_right - second_cell_x
    first_row_y = divider_y + 1
    first_row_height = row_divider_y - first_row_y
    second_row_y = row_divider_y + 1
    second_row_height = grid_bottom - second_row_y
    first_padding_x = first_cell_x + 16
    second_padding_x = second_cell_x + 16

    elements.append(
        rectangle(
            first_cell_x,
            first_row_y,
            first_cell_width,
            first_row_height,
            INACTIVE_CELL,
        )
    )
    elements.append(
        rectangle(
            second_cell_x,
            first_row_y,
            second_cell_width,
            first_row_height,
            GREEN_CELL,
        )
    )
    elements.append(
        rectangle(
            first_cell_x,
            second_row_y,
            first_cell_width,
            second_row_height,
            GREEN_CELL,
        )
    )
    elements.append(
        {
            "type": "rectangle",
            "size": [second_cell_width, second_row_height],
            "position": [second_cell_x, second_row_y],
            "corner_radius": 14,
            "corners": [False, False, True, False],
            "color": WARNING_CELL,
        }
    )
    elements.append(rectangle(label_x, divider_y, FULL_WIDTH - 48, 1, grid_color))
    elements.append(rectangle(label_x, row_divider_y, FULL_WIDTH - 48, 1, grid_color))
    elements.append(
        rectangle(first_divider_x, grid_top, 1, grid_bottom - grid_top, grid_color)
    )
    elements.append(
        rectangle(second_divider_x, grid_top, 1, grid_bottom - grid_top, grid_color)
    )
    elements.append(
        {
            "type": "rectangle",
            "size": [grid_right - grid_left, grid_bottom - grid_top],
            "position": [grid_left, grid_top],
            "corner_radius": 14,
            "outline_color": PANEL_OUTLINE,
            "outline_width": 1,
        }
    )

    elements.append(
        text_element(
            "Interactive designs & web pages",
            first_padding_x,
            header_y,
            12,
            "SemiBold",
            TEXT,
        )
    )
    elements.append(
        text_element(
            "Static designs as images",
            second_padding_x,
            header_y,
            12,
            "SemiBold",
            TEXT,
        )
    )

    elements.append(
        text_element("boceto", label_x + 16, first_row_y + 20, 15, "Bold", GOLD)
    )
    elements.append(
        text_element("YAML / JSON", label_x + 16, first_row_y + 46, 9, "Medium", MUTED)
    )
    elements.append(
        text_element("HTML + CSS", label_x + 16, second_row_y + 20, 15, "Bold", CYAN)
    )
    elements.append(
        text_element(
            "Playwright (Chromium)",
            label_x + 16,
            second_row_y + 46,
            9,
            "Medium",
            CYAN_LIGHT,
        )
    )

    elements.append(
        text_element("-", first_padding_x, first_row_y + 48, 12, "Bold", DIM_TEXT)
    )
    elements.append(
        text_element(
            "Not supported by design",
            first_padding_x + 18,
            first_row_y + 48,
            12,
            "Medium",
            DIM_TEXT,
        )
    )

    for line_index, line_text in enumerate(
        (
            "Smaller footprint",
            "Faster render times",
            "More secure: No browser, no scripts, no network",
        )
    ):
        safety_bullet(
            elements,
            second_padding_x,
            first_row_y + 28 + line_index * 24,
            "\u2713",
            GREEN,
            line_text,
        )

    for line_index, line_text in enumerate(
        (
            "Supports interactivity",
            "Powerful when well secured",
        )
    ):
        safety_bullet(
            elements,
            first_padding_x,
            second_row_y + 33 + line_index * 24,
            "\u2713",
            GREEN,
            line_text,
        )

    for line_index, line_text in enumerate(
        (
            "Convoluted rendering workflow",
            "Insecure unless isolated and inputs validated",
        )
    ):
        safety_bullet(
            elements,
            second_padding_x,
            second_row_y + 34 + line_index * 24,
            "\u00d7",
            WARNING,
            line_text,
        )


def build_spec() -> dict[str, Any]:
    """Build the boceto spec for the comparison graphic from results.json."""
    payload = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    designs = payload["designs"]
    skill_tokens = payload["environment"]["skill_tokens"]

    boceto_time = statistics.median(
        item["boceto"]["time_median_ms"] for item in designs
    )
    html_time = statistics.median(item["html"]["time_median_ms"] for item in designs)
    boceto_memory = statistics.median(
        item["boceto"]["memory_median_mb"] for item in designs
    )
    html_memory = statistics.median(
        item["html"]["memory_median_mb"] for item in designs
    )
    boceto_bytes = statistics.median(item["boceto"]["bytes"] for item in designs)
    html_bytes = statistics.median(item["html"]["bytes"] for item in designs)
    boceto_tokens = sum(item["boceto"]["tokens"] for item in designs)
    html_tokens = sum(item["html"]["tokens"] for item in designs)
    boceto_with_skill = boceto_tokens + skill_tokens
    boceto_png = sum(item["boceto"]["output_bytes"] for item in designs)
    html_png = sum(item["html"]["output_bytes"] for item in designs)

    elements: list[dict[str, Any]] = [
        rectangle(0, 0, WIDTH, HEIGHT, BACKGROUND),
        text_element(
            "boceto vs Playwright (HTML+CSS)",
            WIDTH // 2,
            22,
            32,
            "Black",
            TEXT,
            "top-center",
        ),
        text_element(
            "10 realistic card designs · median per design · lower is better",
            WIDTH // 2,
            64,
            13,
            "Medium",
            MUTED,
            "top-center",
        ),
    ]

    metric_panel(
        elements,
        LEFT_MARGIN,
        TOP_ROW_Y,
        "Render time",
        f"{format_number(html_time / boceto_time, 1)}x faster",
        [
            (
                "boceto",
                f"{format_number(boceto_time / 1000, 2)} s",
                boceto_time / html_time,
            ),
            ("HTML + CSS", f"{format_number(html_time / 1000, 2)} s", 1.0),
        ],
    )
    metric_panel(
        elements,
        LEFT_MARGIN + PANEL_WIDTH + PANEL_GAP,
        TOP_ROW_Y,
        "Peak memory",
        f"{format_number(html_memory / boceto_memory, 1)}x less memory",
        [
            (
                "boceto",
                f"{format_number(boceto_memory, 1)} MB",
                boceto_memory / html_memory,
            ),
            ("HTML + CSS", f"{format_number(html_memory, 1)} MB", 1.0),
        ],
    )
    metric_panel(
        elements,
        LEFT_MARGIN,
        SECOND_ROW_Y,
        "Source size",
        f"{format_number(html_bytes / boceto_bytes, 1)}x smaller source",
        [
            (
                "boceto",
                f"{format_number(boceto_bytes / 1024, 1)} KB",
                boceto_bytes / html_bytes,
            ),
            ("HTML + CSS", f"{format_number(html_bytes / 1024, 1)} KB", 1.0),
        ],
        accent=GREEN,
    )
    token_panel(
        elements,
        LEFT_MARGIN + PANEL_WIDTH + PANEL_GAP,
        SECOND_ROW_Y,
        int(Decimal(str(boceto_tokens)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
        int(
            Decimal(str(boceto_with_skill)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        ),
        int(Decimal(str(html_tokens)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
        skill_tokens,
    )
    metric_panel(
        elements,
        LEFT_MARGIN,
        THIRD_ROW_Y,
        "PNG output · 10 designs",
        f"{format_number(html_png / boceto_png, 2)}x smaller",
        [
            (
                "boceto",
                f"{format_number(boceto_png / 1024)} KB",
                boceto_png / html_png,
            ),
            ("HTML + CSS", f"{format_number(html_png / 1024)} KB", 1.0),
        ],
        accent=GREEN,
    )
    metric_panel(
        elements,
        LEFT_MARGIN + PANEL_WIDTH + PANEL_GAP,
        THIRD_ROW_Y,
        "Install footprint",
        f"{format_number(INSTALL_HTML_MB / INSTALL_BOCETO_MB)}x smaller",
        [
            (
                "boceto",
                f"{format_number(INSTALL_BOCETO_MB, 1)} MB",
                INSTALL_BOCETO_MB / INSTALL_HTML_MB,
            ),
            ("HTML + CSS", f"{format_number(INSTALL_HTML_MB)} MB", 1.0),
        ],
        accent=GREEN,
        note="Python environment vs Chromium build",
    )
    safety_section(elements)
    return {
        "width": WIDTH,
        "height": HEIGHT,
        "background_color": BACKGROUND,
        "elements": elements,
    }


def main() -> None:
    """Render the comparison graphic to benchmarks/comparison.png."""
    spec = build_spec()
    image = render_card(spec, base_path=REPOSITORY)
    image.convert("RGB").save(OUTPUT_PATH)
    print(f"Wrote {OUTPUT_PATH} ({image.width}x{image.height})")


if __name__ == "__main__":
    main()
