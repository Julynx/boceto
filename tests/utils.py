"""
This module provides utilities for comparing rendered images in tests.
"""

from pathlib import Path

from PIL import Image, ImageChops


def compare_images(
    actual_path: Path, expected_path: Path
) -> tuple[float, float, float]:
    """
    Compares two images and returns difference metrics.

    Args:
        actual_path (Path): Path to the rendered image.
        expected_path (Path): Path to the expected image.

    Returns:
        Tuple[float, float, float]: A tuple containing:
            - max_diff (float): Maximum pixel difference (0-255).
            - avg_diff (float): Average pixel difference.
            - percent_diff (float): Percentage of pixels that are different.

    Raises:
        ValueError: If images have different sizes or cannot be opened.
    """
    try:
        actual = Image.open(actual_path).convert("RGBA")
        expected = Image.open(expected_path).convert("RGBA")
    except Exception as exc:
        raise ValueError(f"Error opening images: {exc}") from exc

    if actual.size != expected.size:
        raise ValueError(
            f"Images have different sizes: {actual.size} vs {expected.size}"
        )

    difference = ImageChops.difference(actual, expected)
    red, green, blue, alpha = difference.split()
    max_channel = ImageChops.lighter(
        ImageChops.lighter(red, green), ImageChops.lighter(blue, alpha)
    )

    histogram = max_channel.histogram()
    max_diff = max(value for value, count in enumerate(histogram) if count)
    avg_diff = sum(value * count for value, count in enumerate(histogram)) / (
        actual.size[0] * actual.size[1]
    )
    percent_diff = 100 * sum(histogram[1:]) / (actual.size[0] * actual.size[1])

    return max_diff, avg_diff, percent_diff
