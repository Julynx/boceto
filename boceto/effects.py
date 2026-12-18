"""
Element-level visual effects shared by all renderers.

Effects are applied to the transparent layer an element was drawn on, after the
element geometry is known: rotation, blur, drop shadow and opacity. The effects
decorate the element without ever moving it: the element content stays anchored
to its bounding box, and the returned bounding box is the element geometry,
whatever the shadow offset, blur radius or rotation angle are. When no effect is
requested the layer is composited unchanged, so specs without effects render
exactly as before.
"""

import math
from typing import Any

from PIL import Image, ImageFilter

BLUR_MARGIN_FACTOR = 3

EFFECT_KEYS = ("blur", "shadow", "rotation", "opacity")

# Content position of the element box inside the processed region.
ContentBox = tuple[int, int, int, int]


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

    The layer is cropped around the element bounding box with a symmetric
    margin large enough to hold every effect, processed, and returned together
    with the position where it must be pasted back onto the card and the
    element bounding box. The margin may extend past the card edges; crop pads
    those areas with transparency.

    Args:
        layer (Image.Image): Transparent card-sized layer holding the element.
        element (Dict[str, Any]): The element specification.
        bbox (Tuple[int, int, int, int]): Element bounding box on the layer.

    Returns:
        Tuple of (region image, paste position, element bounding box). The
        region may be empty when the element lies entirely outside the card.
    """
    blur = float(element.get("blur") or 0)
    shadow = element.get("shadow") or {}
    offset = tuple(int(value) for value in (shadow.get("offset") or (0, 0)))
    shadow_blur = float(shadow.get("blur") or 0)
    rotation = float(element.get("rotation") or 0)
    opacity_value = element.get("opacity")
    opacity = float(opacity_value) if opacity_value is not None else 100

    margin = _compute_margin(blur, shadow_blur, offset)

    # The margin is symmetric around the element, so the element content sits
    # centered in the region and no effect displaces it.
    crop_box = (
        bbox[0] - margin,
        bbox[1] - margin,
        bbox[2] + margin,
        bbox[3] + margin,
    )
    region = layer.crop(crop_box)
    content_box: ContentBox = (
        margin,
        margin,
        margin + bbox[2] - bbox[0],
        margin + bbox[3] - bbox[1],
    )

    if rotation:
        region, content_box = _apply_rotation(region, content_box, rotation)

    if blur:
        region = region.filter(ImageFilter.GaussianBlur(blur))

    if offset[0] or offset[1] or shadow_blur:
        region, content_box = _apply_shadow(region, content_box, offset, shadow)

    if opacity < 100:
        region = _apply_opacity(region, opacity)

    paste_pos = (
        round(bbox[0] - content_box[0]),
        round(bbox[1] - content_box[1]),
    )
    region, paste_pos = _clip_to_card(region, paste_pos, layer.size)
    return region, paste_pos, bbox


def _compute_margin(blur: float, shadow_blur: float, offset: tuple[int, int]) -> int:
    """Computes the crop margin needed for blur and shadow effects."""
    blur_margin = math.ceil(BLUR_MARGIN_FACTOR * max(blur, shadow_blur))
    shadow_reach = max(abs(offset[0]), abs(offset[1])) if any(offset) else 0
    return blur_margin + shadow_reach


def _apply_rotation(
    region: Image.Image,
    content_box: ContentBox,
    rotation: float,
) -> tuple[Image.Image, ContentBox]:
    """
    Rotates the region around the element center, expanding the canvas.

    Rotation runs while the element content is still centered in the region,
    so the rotated content center lands on the expanded region center.
    """
    rotated = region.rotate(rotation, expand=True, resample=Image.BICUBIC)
    width = content_box[2] - content_box[0]
    height = content_box[3] - content_box[1]
    left = round((rotated.width - width) / 2)
    top = round((rotated.height - height) / 2)
    return rotated, (left, top, left + width, top + height)


def _apply_shadow(
    region: Image.Image,
    content_box: ContentBox,
    offset: tuple[int, int],
    shadow: dict[str, Any],
) -> tuple[Image.Image, ContentBox]:
    """
    Composites a drop shadow as its own layer under the region content.

    The shadow is built from the content silhouette, shifted by the offset and
    blurred on an independent canvas, so it never alters the content position.

    Args:
        region (Image.Image): Region holding the (possibly rotated and blurred)
            element content.
        content_box (ContentBox): Content bounding box inside the region.
        offset (Tuple[int, int]): Shadow offset in pixels.
        shadow (Dict[str, Any]): Shadow specification.

    Returns:
        Tuple of (region image with the shadow composited under the content,
        shifted content bounding box).
    """
    shadow_color = tuple(shadow.get("color") or (0, 0, 0, 255))
    shadow_blur = float(shadow.get("blur") or 0)

    expanded_size = (region.width + abs(offset[0]), region.height + abs(offset[1]))
    content_offset = (max(0, -offset[0]), max(0, -offset[1]))
    shadow_offset = (max(0, offset[0]), max(0, offset[1]))

    silhouette = Image.new("RGBA", region.size, (*shadow_color[:3], 255))
    alpha = region.split()[3]
    if len(shadow_color) > 3 and shadow_color[3] < 255:
        color_alpha = shadow_color[3]
        alpha = alpha.point(lambda value: value * color_alpha // 255)
    silhouette.putalpha(alpha)
    if shadow_blur:
        silhouette = silhouette.filter(ImageFilter.GaussianBlur(shadow_blur))

    shadow_canvas = Image.new("RGBA", expanded_size, (0, 0, 0, 0))
    shadow_canvas.paste(silhouette, shadow_offset)
    content_canvas = Image.new("RGBA", expanded_size, (0, 0, 0, 0))
    content_canvas.paste(region, content_offset)
    shadow_canvas.alpha_composite(content_canvas)

    return shadow_canvas, tuple(
        coordinate + shift
        for coordinate, shift in zip(content_box, content_offset, strict=False)
    )


def _apply_opacity(region: Image.Image, opacity: float) -> Image.Image:
    """Scales the region alpha by an opacity percentage."""
    alpha = region.split()[3]
    alpha = alpha.point(lambda value: int(value * opacity / 100))
    region.putalpha(alpha)
    return region


def _clip_to_card(
    region: Image.Image, paste_pos: tuple[int, int], card_size: tuple[int, int]
) -> tuple[Image.Image, tuple[int, int]]:
    """Crops the region to the part that falls inside the card."""
    left = max(0, paste_pos[0])
    top = max(0, paste_pos[1])
    right = min(card_size[0], paste_pos[0] + region.width)
    bottom = min(card_size[1], paste_pos[1] + region.height)
    if left >= right or top >= bottom:
        return Image.new("RGBA", (0, 0)), (left, top)
    box = (
        left - paste_pos[0],
        top - paste_pos[1],
        right - paste_pos[0],
        bottom - paste_pos[1],
    )
    return region.crop(box), (left, top)
