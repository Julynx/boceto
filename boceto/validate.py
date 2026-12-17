"""
This module provides functions for validating and transforming card specifications.

Colors in any supported format are normalized to [r, g, b, a] integer lists, so the
element specs below stay integer-based. Percentage geometry strings ("50%") are
resolved to pixels and text/font aliases are normalized before validation, so the
jval specs stay single-typed.
"""

import math
from typing import Any

from jval import validate

from boceto.colors import parse_color

ELEMENT_SPEC: dict[str, Any] = {
    "?*id": "<?str>",
    "*type": "<?str>",
    "?*position": ["<?float>"],
    "?*relative_to": ["<?str>"],
    "?*anchor": "<?str>",
    "?*opacity": "<?float>",
    "?*rotation": "<?float>",
    "?*blur": "<?float>",
    "?*shadow": {
        "?*offset": ["<?float>"],
        "?*blur": "<?float>",
        "?*color": ["<?int>"],
    },
}

TEXT_SPEC: dict[str, Any] = {
    "*text": "<?str>",
    "?*color": ["<?int>"],
    "?*font_path": ["<?str>"],
    "?*font_size": "<?int>",
    "?*font_variant": "<?str>",
    "?*line_spacing": "<?int>",
    "?*letter_spacing": "<?int>",
    "?*width": "<?float>",
    "?*overflow": "<?str>",
    "?*align": "<?str>",
    "?*stroke_width": "<?int>",
    "?*stroke_color": ["<?int>"],
}

IMAGE_SPEC: dict[str, Any] = {
    "*path": "<?str>",
    "?*filters": {
        "?*crop_top": "<?int>",
        "?*crop_bottom": "<?int>",
        "?*crop_left": "<?int>",
        "?*crop_right": "<?int>",
        "?*crop_box": ["<?int>"],
        "?*rotate": "<?int>",
        "?*flip": "<?str>",
        "?*resize": ["<?int>"],
        "?*opacity": "<?int>",
        "?*saturate": "<?float>",
        "?*contrast": "<?float>",
        "?*brightness": "<?float>",
        "?*greyscale": "<?bool>",
        "?*blur": "<?float>",
    },
}

SHAPE_COLOR_KEYS: dict[str, Any] = {
    "?*color": ["<?int>"],
    "?*outline_color": ["<?int>"],
    "?*outline_width": "<?int>",
    "?*gradient": {
        "?*from": ["<?int>"],
        "?*to": ["<?int>"],
        "?*type": "<?str>",
        "?*angle": "<?float>",
    },
}

SPECS_FOR_TYPE: dict[str, dict[str, Any]] = {
    "text": TEXT_SPEC,
    "image": IMAGE_SPEC,
    "circle": {"*radius": "<?int>"} | SHAPE_COLOR_KEYS,
    "ellipse": {"*size": ["<?float>"]} | SHAPE_COLOR_KEYS,
    "polygon": {"*points": [["<?float>"]]} | SHAPE_COLOR_KEYS,
    "regular-polygon": {
        "*radius": "<?int>",
        "*sides": "<?int>",
        "?*rotation": "<?float>",
    } | SHAPE_COLOR_KEYS,
    "rectangle": {
        "*size": ["<?float>"],
        "?*corners": ["<?bool>"],
        "?*corner_radius": "<?int>",
    } | SHAPE_COLOR_KEYS,
    "line": {
        "?*thickness": "<?int>",
        "?*color": ["<?int>"],
    },
}

CARD_SPEC: dict[str, Any] = {
    "?*id": "<?str>",
    "*width": "<?int>",
    "*height": "<?int>",
    "?*background_color": ["<?int>"],
    "*elements": [],
}

GRADIENT_COLOR_KEYS = ("from", "to")

OVERFLOW_MODES = ("wrap", "fit", "crop", "overflow")
OVERFLOW_TRUE_VALUES = (True, 1, "true", "yes")
OVERFLOW_FALSE_VALUES = (False, 0, "false", "no")

AXIS_PAIR_KEYS = ("position", "size", "end")
AXIS_SCALAR_KEYS = ("width",)
PERCENT_SUFFIX = "%"


def validate_element(element: dict[str, Any], element_type: str):
    """
    Validates an element of a card against a spec, raising an exception
    if it does not meet the spec.

    Args:
        element (dict): The card element.
        element_type (str): The element type.

    Raises:
        ValueError: If the element type is unknown.
        jval.exceptions.ValidationException: If the element does not match the spec.
    """
    if element_type not in SPECS_FOR_TYPE:
        raise ValueError(f"Unknown element type: {element_type}")
    spec = ELEMENT_SPEC | SPECS_FOR_TYPE[element_type]
    validate(element, spec)


def validate_card(card: dict[str, Any]):
    """
    Validates a card against a spec, raising an exception
    if it does not meet the spec.

    Args:
        card (Dict[str, Any]): The card.

    Raises:
        ValueError: If the element type is unknown.
        jval.exceptions.ValidationException: If the card or an element does not
            match the spec.
    """
    validate(card, CARD_SPEC)
    for element in card["elements"]:
        validate_element(element, element["type"])


SCALABLE_SCALAR_KEYS = (
    "radius", "font_size", "line_spacing", "letter_spacing",
    "corner_radius", "outline_width", "stroke_width", "thickness", "blur",
)
SCALABLE_PAIR_KEYS = ("size", "offset", "end")
GEOMETRY_FILTER_KEYS = ("crop_top", "crop_bottom", "crop_left", "crop_right", "resize")


def scale_card(card: dict[str, Any], scale: float) -> dict[str, Any]:
    """
    Scales every geometric value in the card by a uniform factor.

    Scales the canvas size, element positions, sizes, radii, font sizes,
    spacings, outline and stroke widths, image crops, line ends and polygon
    points. A scale of 1 leaves the card unchanged.

    Args:
        card (Dict[str, Any]): The card.
        scale (float): The scale factor.

    Return:
        Dict[str, Any]: The scaled card.
    """
    if scale == 1:
        return card
    if scale <= 0:
        raise ValueError(f"Scale must be positive, got {scale}")

    card = dict(card)
    card["width"] = _scale_value(card["width"], scale)
    card["height"] = _scale_value(card["height"], scale)
    for element in card.get("elements", []):
        if not isinstance(element, dict):
            continue
        scale_element(element, scale)
    return card


def scale_element(element: dict[str, Any], scale: float) -> None:
    """Scales the geometric values of one element in place."""
    if "position" in element:
        element["position"] = _scale_components(element["position"], scale)
    if "points" in element:
        element["points"] = [
            _scale_components(point, scale) for point in element["points"]
        ]
    for key in SCALABLE_PAIR_KEYS:
        if key in element:
            element[key] = _scale_components(element[key], scale)
    for key in SCALABLE_SCALAR_KEYS:
        if key in element:
            element[key] = _scale_value(element[key], scale)
    if "shadow" in element:
        shadow = element["shadow"]
        if "offset" in shadow:
            shadow["offset"] = _scale_components(shadow["offset"], scale)
        if "blur" in shadow:
            shadow["blur"] = _scale_value(shadow["blur"], scale)
    if "filters" in element:
        element["filters"] = scale_filters(element["filters"], scale)


def scale_filters(filters: dict[str, Any], scale: float) -> dict[str, Any]:
    """Scales the geometric image filter values of one element in place."""
    filters = dict(filters)
    for key in GEOMETRY_FILTER_KEYS:
        if key in filters:
            value = filters[key]
            if isinstance(value, (list, tuple)):
                filters[key] = _scale_components(value, scale)
            else:
                filters[key] = _scale_value(value, scale)
    return filters


def _scale_components(value: Any, scale: float) -> list[float]:
    """Scales each component of a coordinate pair or point list."""
    return [_scale_value(component, scale) for component in value]


def _scale_value(value: Any, scale: float) -> int | float:
    """Scales one numeric value, keeping integers exact where possible."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    scaled = value * scale
    if isinstance(value, int) and scaled == int(scaled):
        return int(scaled)
    return scaled


def transform_card(card: dict[str, Any]) -> dict[str, Any]:
    """
    Perform automatic transformations on the card and its elements:
    cast the "text" property of text elements to str, treat NaN as None,
    normalize colors from hex strings or names to [r, g, b, a] lists, resolve
    percentage geometry values to pixels, and normalize font and overflow
    aliases to their canonical forms.

    Args:
        card (Dict[str, Any]): The card.

    Return:
        Dict[str, Any]: The transformed card with all automatic casts applied.
    """
    card = transform_colors(card)
    card = resolve_percentages(card)
    for element in card.get("elements", []):
        if isinstance(element, str):
            raise ValueError(f"Element '{element}' cannot be empty")
        transform_aliases(element)
        if element.get("type") == "text" and "text" in element:
            element["text"] = transform_text(element["text"])

    return card


def transform_text(text: Any) -> str | None:
    """Casts a text value to str, treating NaN as None."""
    if text is None or (isinstance(text, float) and math.isnan(text)):
        return None
    return str(text)


def transform_aliases(element: dict[str, Any]) -> None:
    """Normalizes font fallback and overflow aliases on a text element."""
    if isinstance(element.get("font_path"), str):
        element["font_path"] = [element["font_path"]]
    if "overflow" in element:
        element["overflow"] = normalize_overflow(element["overflow"])


def normalize_overflow(value: Any) -> str:
    """
    Normalizes an overflow value to one of the overflow mode names.

    Truthy aliases (true, 1, yes) map to "overflow" and falsy aliases
    (false, 0, no) map to "crop".

    Raises:
        ValueError: If the value is not an overflow mode or alias.
    """
    if value in OVERFLOW_TRUE_VALUES:
        return "overflow"
    if value in OVERFLOW_FALSE_VALUES:
        return "crop"
    if value in OVERFLOW_MODES:
        return value
    raise ValueError(
        f"Invalid overflow mode: {value!r}. "
        f"Expected one of {', '.join(OVERFLOW_MODES)} "
        "(or true/false, 1/0, yes/no)."
    )


def transform_colors(card: dict[str, Any]) -> dict[str, Any]:
    """Normalizes every color in the card to [r, g, b, a] lists."""
    if "background_color" in card:
        card["background_color"] = _normalize_color(card["background_color"])
    for element in card.get("elements", []):
        if not isinstance(element, dict):
            continue
        for key in ("color", "stroke_color", "outline_color"):
            if key in element:
                element[key] = _normalize_color(element[key])
        if "shadow" in element and "color" in element["shadow"]:
            element["shadow"]["color"] = _normalize_color(element["shadow"]["color"])
        if "gradient" in element:
            gradient = element["gradient"]
            for key in GRADIENT_COLOR_KEYS:
                if key in gradient:
                    gradient[key] = _normalize_color(gradient[key])
    return card


def resolve_percentages(card: dict[str, Any]) -> dict[str, Any]:
    """
    Resolves percentage geometry values to pixels.

    Percentages are relative to the canvas: the horizontal axis uses the card
    width, the vertical axis uses the card height. Scalar limits use the card
    width.

    Args:
        card (Dict[str, Any]): The card.

    Return:
        Dict[str, Any]: The card with all percentage values replaced by pixels.
    """
    canvas_size = (card["width"], card["height"])
    for element in card.get("elements", []):
        if not isinstance(element, dict):
            continue
        for key in AXIS_PAIR_KEYS:
            if key in element:
                element[key] = _resolve_axis_pair(element[key], canvas_size)
        for key in AXIS_SCALAR_KEYS:
            if key in element:
                element[key] = _resolve_scalar(element[key], canvas_size[0])
        if "points" in element:
            element["points"] = [
                _resolve_axis_pair(point, canvas_size) for point in element["points"]
            ]
        shadow = element.get("shadow")
        if shadow and "offset" in shadow:
            shadow["offset"] = _resolve_axis_pair(shadow["offset"], canvas_size)
    return card


def _resolve_axis_pair(value: Any, canvas_size: tuple[int, int]) -> list[float]:
    """Resolves a coordinate list against the canvas size (x, y alternating)."""
    return [
        _resolve_scalar(component, canvas_size[index % 2])
        for index, component in enumerate(value)
    ]


def _resolve_scalar(value: Any, reference: int) -> float:
    """Resolves one geometry value against a reference dimension."""
    if isinstance(value, str) and value.strip().endswith(PERCENT_SUFFIX):
        percentage = float(value.strip().removesuffix(PERCENT_SUFFIX))
        return percentage / 100 * reference
    return float(value)


def _normalize_color(value: Any) -> list[int]:
    """Parses a color value and returns it as an [r, g, b, a] list."""
    return list(parse_color(value))
