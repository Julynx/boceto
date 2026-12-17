"""
Element-level visual effects shared by all renderers.

Effects are applied to the transparent layer an element was drawn on, after the
element geometry is known: blur, drop shadow, rotation and opacity. When no
effect is requested the layer is composited unchanged, so specs without
effects render exactly as before.
"""

import math
from typing import Any

from PIL import Image, ImageFilter

BLUR_MARGIN_FACTOR = 3

EFFECT_KEYS = ("blur", "shadow", "rotation", "opacity")


def has_element_effects(element: dict[str, Any]) -> bool:
    """Returns True when the element requests any layer effect."""
    if any(element.get(key) is not None for key in EFFECT_KEYS):
        return True
    shadow = element.get("shadow")
    return isinstance(shadow, dict) and bool(
        shadow.get("offset") or shadow.get("blur")
    )


def apply_effects(
    layer: Image.Image, element: dict[str, Any], bbox: tuple[int, int, int, int]
) -> tuple[Image.Image, tuple[int, int], tuple[int, int, int, int]]:
    """
    Applies the element's effects to its layer and returns the result.

    The layer is cropped to the element bounding box plus margins, processed,
    and returned together with the position where it must be pasted back onto
    the card and the final bounding box of the element.

    Args:
        layer (Image.Image): Transparent card-sized layer holding the element.
        element (Dict[str, Any]): The element specification.
        bbox (Tuple[int, int, int, int]): Element bounding box on the layer.

    Returns:
        Tuple of (region image, paste position, final bounding box).
    """
    blur = float(element.get("blur") or 0)
    shadow = element.get("shadow") or {}
    offset = tuple(int(value) for value in (shadow.get("offset") or (0, 0)))
    shadow_blur = float(shadow.get("blur") or 0)
    rotation = float(element.get("rotation") or 0)
    opacity_value = element.get("opacity")
    opacity = float(opacity_value) if opacity_value is not None else 100

    margin = _compute_margin(blur, shadow_blur, offset)

    crop_box = _clamp_box(
        (
            bbox[0] - margin,
            bbox[1] - margin,
            bbox[2] + margin,
            bbox[3] + margin,
        ),
        layer.size,
    )
    region = layer.crop(crop_box)
    region_origin = (crop_box[0], crop_box[1])
    content_origin = (bbox[0] - crop_box[0], bbox[1] - crop_box[1])

    if blur:
        region = region.filter(ImageFilter.GaussianBlur(blur))

    if shadow.get("offset") or shadow.get("blur"):
        region, content_origin = _apply_shadow(region, element, content_origin)

    if rotation:
        region, content_origin = _apply_rotation(region, content_origin, rotation)

    if opacity < 100:
        region = _apply_opacity(region, opacity)

    paste_pos = (
        region_origin[0] - content_origin[0],
        region_origin[1] - content_origin[1],
    )
    final_bbox = (
        paste_pos[0] + content_origin[0],
        paste_pos[1] + content_origin[1],
        paste_pos[0] + content_origin[0] + region.width,
        paste_pos[1] + content_origin[1] + region.height,
    )
    return region, paste_pos, final_bbox


def _compute_margin(blur: float, shadow_blur: float, offset: tuple[int, int]) -> int:
    """Computes the crop margin needed for blur and shadow effects."""
    blur_margin = math.ceil(BLUR_MARGIN_FACTOR * max(blur, shadow_blur))
    shadow_reach = max(abs(offset[0]), abs(offset[1])) if any(offset) else 0
    return blur_margin + shadow_reach


def _clamp_box(
    box: tuple[int, int, int, int], size: tuple[int, int]
) -> tuple[int, int, int, int]:
    """Clamps a box to the layer bounds."""
    return (
        max(0, box[0]),
        max(0, box[1]),
        min(size[0], box[2]),
        min(size[1], box[3]),
    )


def _apply_shadow(
    region: Image.Image,
    element: dict[str, Any],
    content_origin: tuple[int, int],
) -> tuple[Image.Image, tuple[int, int]]:
    """Adds a drop shadow under the region content."""
    shadow = element["shadow"]
    offset = tuple(int(value) for value in (shadow.get("offset") or (0, 0)))
    shadow_blur = float(shadow.get("blur") or 0)
    shadow_color = tuple(shadow.get("color") or (0, 0, 0, 255))

    expanded_size = (region.width + abs(offset[0]), region.height + abs(offset[1]))
    expanded = Image.new("RGBA", expanded_size, (0, 0, 0, 0))

    content_pos = (max(0, -offset[0]), max(0, -offset[1]))
    shadow_pos = (max(0, offset[0]), max(0, offset[1]))

    alpha = region.split()[3]
    shadow_layer = Image.new("RGBA", region.size, shadow_color)
    shadow_layer.putalpha(alpha)
    if shadow_blur:
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(shadow_blur))

    expanded.paste(shadow_layer, shadow_pos, shadow_layer)
    expanded.paste(region, content_pos, region)
    return expanded, (
        content_origin[0] + content_pos[0],
        content_origin[1] + content_pos[1],
    )


def _apply_rotation(
    region: Image.Image,
    content_origin: tuple[int, int],
    rotation: float,
) -> tuple[Image.Image, tuple[int, int]]:
    """Rotates the region around its center, expanding the canvas."""
    rotated = region.rotate(rotation, expand=True, resample=Image.BICUBIC)
    shift = (
        (region.width - rotated.width) // 2,
        (region.height - rotated.height) // 2,
    )
    return rotated, (
        content_origin[0] + shift[0],
        content_origin[1] + shift[1],
    )


def _apply_opacity(region: Image.Image, opacity: float) -> Image.Image:
    """Scales the region alpha by an opacity percentage."""
    alpha = region.split()[3]
    alpha = alpha.point(lambda value: int(value * opacity / 100))
    region.putalpha(alpha)
    return region
