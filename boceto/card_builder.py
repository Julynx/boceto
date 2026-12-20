"""
This module contains the CardBuilder class,
which is used to create card images based on a YAML specification.
"""

import traceback
from copy import deepcopy
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from boceto.colors import parse_color
from boceto.logger import logger
from boceto.renderers import ImageRenderer, ShapeRenderer, TextRenderer
from boceto.utils import apply_anchor, pixel_tuple
from boceto.validate import (
    normalize_pixels,
    scale_card,
    transform_card,
    validate_card,
)


class CardBuilder:
    """
    A class to build a card image based on a specification dictionary.
    Attributes:
        spec (Dict[str, Any]): The specification for the card.
        card (Image.Image): The PIL Image object representing the card.
        draw (ImageDraw.ImageDraw): The PIL ImageDraw object for drawing on the card.
        element_positions (Dict[str, Tuple[int, int, int, int]]):
            A dictionary mapping element IDs to their bounding boxes.
    """

    def __init__(
        self, spec: dict[str, Any], base_path: Path | None = None, scale: float = 1
    ):
        """
        Initializes the CardBuilder with a card specification.

        Args:
            spec (Dict[str, Any]): The specification for the card.
            base_path (Optional[Path]): The base path for resolving
                relative file paths of fonts and images.
            scale (float): Uniform scale factor applied to the canvas,
                element geometry and font sizes.

            The spec is deep-copied, so the caller's dictionary is never
            modified, and the same spec dictionary can be rendered repeatedly.
        """
        self.spec = normalize_pixels(scale_card(deepcopy(spec), scale))
        self.base_path = base_path
        width = self.spec.get("width", 250)
        height = self.spec.get("height", 350)
        background_color = parse_color(
            self.spec.get("background_color", (255, 255, 255, 0))
        )
        self.card: Image.Image = Image.new("RGBA", (width, height), background_color)
        self.draw: ImageDraw.ImageDraw = ImageDraw.Draw(self.card, "RGBA")
        self.element_positions: dict[str, tuple[int, int, int, int]] = {}
        if "id" in spec:
            self.element_positions[self.spec["id"]] = (0, 0, width, height)

        self.text_renderer = TextRenderer(base_path)
        self.image_renderer = ImageRenderer(base_path)
        self.shape_renderer = ShapeRenderer()

    def _calculate_absolute_position(self, element: dict[str, Any]) -> tuple[int, int]:
        """
        Calculates the absolute position of an element, resolving relative positioning.

        Args:
            element (dict): The element dictionary.

        Returns:
            tuple: The absolute (x, y) position of the element.

        Raises:
            ValueError: If the referenced element for relative positioning is not found.
        """
        if "relative_to" not in element:
            return pixel_tuple(tuple(element.get("position", [0, 0])))

        relative_identifier, anchor = element["relative_to"]
        if relative_identifier not in self.element_positions:
            raise ValueError(
                f"Element with id '{relative_identifier}' not found "
                "for relative positioning."
            )

        parent_bbox = self.element_positions[relative_identifier]
        anchor_point = apply_anchor(parent_bbox, anchor)

        offset = tuple(
            anchor_point[index % 2] + value
            for index, value in enumerate(element.get("position", [0, 0]))
        )
        return pixel_tuple(offset)

    def _store_element_position(
        self, element_identifier: str, bbox: tuple[int, int, int, int]
    ):
        """Stores the bounding box of an element."""
        self.element_positions[element_identifier] = bbox

    def render(self) -> Image.Image:
        """
        Renders the card image by drawing all elements specified in the
        specification.

        Returns:
            Image.Image: The rendered card image.

        Raises:
            Exception: If an error occurs during rendering.
        """
        self.spec = normalize_pixels(transform_card(self.spec))
        validate_card(self.spec)

        renderers = {
            "text": self._render_text,
            "image": self._render_image,
            "circle": self._render_shape,
            "ellipse": self._render_shape,
            "line": self._render_shape,
            "polygon": self._render_shape,
            "regular-polygon": self._render_shape,
            "rectangle": self._render_shape,
        }

        for element in self.spec.get("elements", []):
            element_type = element.get("type")
            handler = renderers.get(element_type)

            if handler:
                try:
                    handler(element)
                except Exception as exc:
                    logger.error(
                        "Error drawing element %s: %s\n%s",
                        element_type,
                        exc,
                        traceback.format_exc(),
                    )
                    raise
            else:
                raise ValueError(f"Unknown element type: {element_type}")

        return self.card

    def _render_text(self, element: dict[str, Any]):
        """Renders a text element."""
        self.card = self.text_renderer.render(
            self.card,
            element,
            self._calculate_absolute_position,
            self._store_element_position,
        )
        self.draw = ImageDraw.Draw(self.card, "RGBA")

    def _render_image(self, element: dict[str, Any]):
        """Renders an image element."""
        self.card = self.image_renderer.render(
            self.card,
            element,
            self._calculate_absolute_position,
            self._store_element_position,
        )

    def _render_shape(self, element: dict[str, Any]):
        """Renders a shape element."""
        self.card = self.shape_renderer.render(
            self.card,
            element,
            self._calculate_absolute_position,
            self._store_element_position,
        )
        self.draw = ImageDraw.Draw(self.card, "RGBA")

    def build(self, output_path: Path):
        """
        Renders the card and saves it to the given path.

        Args:
            output_path (Path): The path where the card image will be saved.
        """
        card = self.render()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        card.save(output_path)
        logger.info("(✔) Card saved to %s", output_path)
