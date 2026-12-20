"""
This module provides utility functions for text wrapping and positioning.
"""

import math
from collections.abc import Callable

from PIL import ImageFont


def get_wrapped_text(
    text: str,
    font: ImageFont.ImageFont,
    line_length: int,
    measure: Callable[[str], float] | None = None,
) -> str:
    """
    Wraps text to fit within a specified line length using the given font,
    preserving existing newlines.

    Args:
        text (str): The text to wrap.
        font (ImageFont.ImageFont): The font to use for measuring text length.
        line_length (int): The maximum length of each line in pixels.
        measure (Callable): Optional function returning the rendered width of
            one string; defaults to font.getlength.

    Returns:
        str: The wrapped text with newlines inserted where necessary.
    """
    measure = font.getlength if measure is None else measure
    wrapped_lines = []
    for line in text.split("\n"):
        lines = [""]
        for word in line.split():
            line_to_check = f"{lines[-1]} {word}".strip()
            if measure(line_to_check) <= line_length:
                lines[-1] = line_to_check
            else:
                lines.append(word)
        wrapped_lines.extend(lines)
    return "\n".join(wrapped_lines)


def apply_anchor(size: tuple[int, ...], anchor: str) -> tuple[int, int]:
    """
    Applies an anchor to a size tuple to determine the position of an element.
    Args:
        size (Tuple[int, ...]): A tuple representing the size (width, height)
            or a bounding box (x1, y1, x2, y2).
        anchor (str): The anchor position, e.g., "center", "top-left".
    Returns:
        Tuple[int, int]: A tuple representing the position (x, y) based on the anchor.
    """
    if len(size) == (_size_box := 2):
        width, height = size
        position_horizontal, position_vertical = 0, 0
    elif len(size) == (_bounding_box := 4):
        position_horizontal, position_vertical, position_right, position_bottom = size
        width, height = (
            position_right - position_horizontal,
            position_bottom - position_vertical,
        )
    else:
        raise ValueError("Size must be a tuple of 2 or 4 integers.")

    anchor_points = {
        "top-left": (position_horizontal, position_vertical),
        "top-center": (position_horizontal + width // 2, position_vertical),
        "top-right": (position_horizontal + width, position_vertical),
        "middle-left": (position_horizontal, position_vertical + height // 2),
        "center": (
            position_horizontal + width // 2,
            position_vertical + height // 2,
        ),
        "middle-right": (position_horizontal + width, position_vertical + height // 2),
        "bottom-left": (position_horizontal, position_vertical + height),
        "bottom-center": (position_horizontal + width // 2, position_vertical + height),
        "bottom-right": (position_horizontal + width, position_vertical + height),
    }

    if anchor not in anchor_points:
        raise ValueError(f"Unknown anchor: {anchor}")

    return anchor_points[anchor]


def pixel_tuple(values: tuple[object, ...]) -> tuple[int, ...]:
    """
    Converts pixel coordinates to a tuple of rounded integers.

    Args:
        values (Tuple[object, ...]): Pixel coordinate values.

    Returns:
        Tuple[int, ...]: The coordinates rounded to whole pixels.

    Raises:
        ValueError: If a coordinate is not a finite number.
    """
    pixels = []
    for index, value in enumerate(values):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or (isinstance(value, float) and not math.isfinite(value))
        ):
            raise ValueError(
                f"Coordinate at index {index} must be a finite number, got {value!r}"
            )
        pixels.append(round(value))
    return tuple(pixels)
