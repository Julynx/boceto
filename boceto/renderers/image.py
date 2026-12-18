"""
This module contains the ImageRenderer class for drawing images on cards.
"""

import operator
from pathlib import Path
from typing import Any

from PIL import Image

from boceto.effects import apply_effects, has_element_effects
from boceto.image_ops import ImageOps
from boceto.utils import apply_anchor

TRANSPARENT_MODES = ("RGBA", "LA")


class ImageRenderer:
    """
    A class to render image elements on a card.
    """

    def __init__(self, base_path: Path | None = None):
        self.base_path = base_path

    def render(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ):
        """
        Draws an image on the card.
        Args:
            card (Image.Image): The card image object.
            element (Dict[str, Any]): The image element specification.
            calculate_pos_func (callable): Function to calculate absolute position.
            store_pos_func (callable): Function to store element position.
        Returns:
            Image.Image: The updated card image.
        """
        assert element.pop("type") == "image", "Element type must be 'image'"

        path = self._resolve_path(element["path"])
        img = Image.open(path)
        img = ImageOps.apply_filters(img, element.get("filters", {}))

        position = calculate_pos_func(element)
        if "anchor" in element:
            anchor_point = apply_anchor((img.width, img.height), element.pop("anchor"))
            position = tuple(map(operator.sub, position, anchor_point))

        layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        self._paste_image(layer, img, position)

        bbox = (
            position[0],
            position[1],
            position[0] + img.width,
            position[1] + img.height,
        )

        if has_element_effects(element):
            region, paste_pos, final_bbox = apply_effects(layer, element, bbox)
            if region.width and region.height:
                card.alpha_composite(region, dest=paste_pos)
        else:
            card = Image.alpha_composite(card, layer)
            final_bbox = bbox

        if "id" in element:
            store_pos_func(element["id"], final_bbox)

        return card

    def _resolve_path(self, path_str: str) -> Path:
        """Resolves an image path against the base path."""
        path = Path(path_str)
        if not path.is_absolute() and self.base_path:
            potential_path = self.base_path / path
            if potential_path.exists():
                path = potential_path
        if not path.exists():
            raise FileNotFoundError(f"Image not found: {path}")
        return path

    def _paste_image(
        self, layer: Image.Image, img: Image.Image, position: tuple[int, int]
    ):
        """Pastes an image onto the layer, preserving its transparency."""
        if img.mode in TRANSPARENT_MODES or "transparency" in img.info:
            img = img.convert("RGBA")
            layer.paste(img, position, mask=img)
        else:
            layer.paste(img, position)
