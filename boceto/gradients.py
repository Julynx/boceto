"""
Gradient fill generation for shape elements.

A gradient is defined by two colors, a type (linear or radial) and, for linear
gradients, an angle in degrees. Angle 0 fills top-to-bottom; the angle rotates
the gradient direction counter-clockwise.
"""

import math

from PIL import Image


def build_gradient(
    size: tuple[int, int],
    from_color: tuple[int, int, int, int],
    to_color: tuple[int, int, int, int],
    gradient_type: str = "linear",
    angle: float = 0,
) -> Image.Image:
    """
    Builds a gradient image of the given size.

    Args:
        size (Tuple[int, int]): Output (width, height).
        from_color (Tuple[int, int, int, int]): Color at the gradient start.
        to_color (Tuple[int, int, int, int]): Color at the gradient end.
        gradient_type (str): "linear" or "radial".
        angle (float): Linear gradient direction in degrees; 0 is top-to-bottom.

    Returns:
        Image.Image: The gradient as an RGBA image.
    """
    if gradient_type == "radial":
        return _build_radial(size, from_color, to_color)
    if gradient_type == "linear":
        return _build_linear(size, from_color, to_color, angle)
    raise ValueError(
        f"Unknown gradient type: {gradient_type!r}. Expected 'linear' or 'radial'."
    )


def _build_linear(
    size: tuple[int, int],
    from_color: tuple[int, int, int, int],
    to_color: tuple[int, int, int, int],
    angle: float,
) -> Image.Image:
    """
    Builds a linear gradient along the gradient direction.

    Angle 0 fills top-to-bottom; positive angles rotate the direction
    counter-clockwise. Each pixel is placed at the projection of its position
    onto the direction, normalized to the shape extent, so the from color
    covers the starting edge and the to color the opposite edge.
    """
    width, height = size
    angle_rad = math.radians(angle)
    direction = (math.sin(angle_rad), math.cos(angle_rad))
    corners = [(0, 0), (width, 0), (width, height), (0, height)]
    projections = [x * direction[0] + y * direction[1] for x, y in corners]
    start = min(projections)
    extent = max(projections) - start or 1
    image = Image.new("RGBA", size)
    image.putdata(
        [
            _interpolate(
                from_color,
                to_color,
                ((x * direction[0] + y * direction[1]) - start) / extent,
            )
            for y in range(height)
            for x in range(width)
        ]
    )
    return image


def _build_radial(
    size: tuple[int, int],
    from_color: tuple[int, int, int, int],
    to_color: tuple[int, int, int, int],
) -> Image.Image:
    """Builds a radial gradient radiating from the center outwards."""
    width, height = size
    center = ((width - 1) / 2, (height - 1) / 2)
    max_distance = math.hypot(center[0], center[1]) or 1
    image = Image.new("RGBA", size)
    image.putdata(
        [
            _interpolate(
                from_color,
                to_color,
                math.hypot(x - center[0], y - center[1]) / max_distance,
            )
            for y in range(height)
            for x in range(width)
        ]
    )
    return image


def _interpolate(
    from_color: tuple[int, int, int, int],
    to_color: tuple[int, int, int, int],
    fraction: float,
) -> tuple[int, int, int, int]:
    """Interpolates between two colors at a given fraction."""
    return tuple(
        int(start + (end - start) * fraction)
        for start, end in zip(from_color, to_color, strict=False)
    )
