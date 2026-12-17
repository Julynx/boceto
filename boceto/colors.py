"""
Color parsing for card specifications.

Colors are accepted as integer lists [r, g, b] or [r, g, b, a], as hexadecimal
strings (#rgb, #rgba, #rrggbb, #rrggbbaa), or as a small set of named colors.
All forms resolve to an (r, g, b, a) tuple.
"""

import re

NAMED_COLORS: dict[str, tuple[int, int, int, int]] = {
    "black": (0, 0, 0, 255),
    "white": (255, 255, 255, 255),
    "red": (255, 0, 0, 255),
    "green": (0, 128, 0, 255),
    "lime": (0, 255, 0, 255),
    "blue": (0, 0, 255, 255),
    "yellow": (255, 255, 0, 255),
    "cyan": (0, 255, 255, 255),
    "magenta": (255, 0, 255, 255),
    "orange": (255, 165, 0, 255),
    "purple": (128, 0, 128, 255),
    "pink": (255, 192, 203, 255),
    "brown": (165, 42, 42, 255),
    "gray": (128, 128, 128, 255),
    "grey": (128, 128, 128, 255),
    "lightgray": (211, 211, 211, 255),
    "lightgrey": (211, 211, 211, 255),
    "darkgray": (169, 169, 169, 255),
    "darkgrey": (169, 169, 169, 255),
    "transparent": (0, 0, 0, 0),
}

HEX_PATTERN = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

COMPONENT_MAX = 255


def parse_color(value: str | list[int] | tuple[int, ...]) -> tuple[int, int, int, int]:
    """
    Parses a color value into an (r, g, b, a) tuple.

    Accepts integer lists and tuples of length 3 or 4, hexadecimal strings of
    3, 4, 6 or 8 digits, and named colors. Raises ValueError with a clear
    message for any other input.
    """
    if isinstance(value, (list, tuple)):
        return _parse_component_list(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in NAMED_COLORS:
            return NAMED_COLORS[lowered]
        if HEX_PATTERN.match(lowered):
            return _parse_hex(lowered[1:])
    raise ValueError(
        f"Invalid color: {value!r}. Use [r, g, b], [r, g, b, a], "
        "'#rgb', '#rgba', '#rrggbb', '#rrggbbaa', or a named color "
        f"such as {', '.join(sorted(NAMED_COLORS))}."
    )


def _parse_component_list(
    value: list[int] | tuple[int, ...],
) -> tuple[int, int, int, int]:
    """Converts a component list to a validated (r, g, b, a) tuple."""
    if len(value) not in (3, 4):
        raise ValueError(
            f"Invalid color: {value!r}. Component lists must have 3 or 4 values."
        )
    components = tuple(int(component) for component in value)
    for component in components:
        if not 0 <= component <= COMPONENT_MAX:
            raise ValueError(
                f"Invalid color: {value!r}. Components must be between 0 and 255."
            )
    if len(components) == 3:
        return (*components, COMPONENT_MAX)
    return components


def _parse_hex(digits: str) -> tuple[int, int, int, int]:
    """Converts hexadecimal color digits to an (r, g, b, a) tuple."""
    if len(digits) in (3, 4):
        digits = "".join(digit * 2 for digit in digits)
    if len(digits) == 6:
        digits += "ff"
    red, green, blue, alpha = (
        int(digits[index : index + 2], 16) for index in (0, 2, 4, 6)
    )
    return (red, green, blue, alpha)
