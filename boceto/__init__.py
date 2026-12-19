"""Boceto: render a single card image from a YAML or JSON specification."""

from pathlib import Path
from typing import Any

from PIL import Image

from boceto.card_builder import CardBuilder
from boceto.spec_loader import load_spec

__version__ = "0.2.0"

__all__ = ["CardBuilder", "load_spec", "render_card"]


def render_card(
    spec: dict[str, Any],
    base_path: Path | None = None,
    scale: float = 1,
) -> Image.Image:
    """
    Renders a card image from a specification dictionary.

    Args:
        spec (Dict[str, Any]): The card specification.
        base_path (Optional[Path]): Base path for resolving relative file
            paths of fonts and images.
        scale (float): Uniform scale factor applied to the canvas, element
            geometry and font sizes.

    Returns:
        Image.Image: The rendered card as an RGBA image.
    """
    return CardBuilder(spec, base_path, scale).render()
