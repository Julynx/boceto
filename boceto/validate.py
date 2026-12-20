"""
This module provides functions for validating and transforming card specifications.

Colors in any supported format are normalized to [r, g, b, a] integer lists, so the
element specs below stay integer-based. Percentage geometry strings ("50%") are
resolved to pixels and text/font aliases are normalized before validation, so the
jval specs stay single-typed. A fill color may also be a gradient object
({gradient, from, to, angle}); gradients are validated against their own spec and
kept as normalized dicts for the renderers.

The transforms only rewrite values with the shape they expect: anything else is
left untouched so validate_card reports it as a standard jval validation error
instead of crashing.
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
        "?*rounded_corners": "<?int>",
    },
}

SHAPE_COLOR_KEYS: dict[str, Any] = {
    "?*color": ["<?int>"],
    "?*outline_color": ["<?int>"],
    "?*outline_width": "<?int>",
}

# Schema of a gradient fill color. Validated separately because jval specs
# cannot express a plain-color-or-dict union for the same key.
GRADIENT_SPEC: dict[str, Any] = {
    "*gradient": "<?str>",
    "*from": ["<?int>"],
    "*to": ["<?int>"],
    "?*angle": "<?float>",
}

GRADIENT_TYPES = ("linear", "radial")

SPECS_FOR_TYPE: dict[str, dict[str, Any]] = {
    "text": TEXT_SPEC,
    "image": IMAGE_SPEC,
    "circle": {"*radius": "<?int>"} | SHAPE_COLOR_KEYS,
    "ellipse": {"*size": ["<?float>"]} | SHAPE_COLOR_KEYS,
    "polygon": {"*points": [["<?float>"]]} | SHAPE_COLOR_KEYS,
    "regular-polygon": {
        "*radius": "<?int>",
        "*sides": "<?int>",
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

# Exact number of coordinates per geometry key and element type. jval checks
# item types but not list lengths, so pair lengths are checked here.
PAIR_LENGTH_RULES: dict[str, dict[str, int]] = {
    "text": {"position": 2},
    "image": {"position": 2},
    "circle": {"position": 2},
    "ellipse": {"position": 2, "size": 2},
    "polygon": {"position": 2},
    "regular-polygon": {"position": 2},
    "rectangle": {"position": 2, "size": 2},
    "line": {"position": 4},
}

OVERFLOW_MODES = ("wrap", "fit", "crop", "overflow")
OVERFLOW_TRUE_VALUES = (True, 1, "true", "yes")
OVERFLOW_FALSE_VALUES = (False, 0, "false", "no")

AXIS_PAIR_KEYS = ("position", "size", "end")
AXIS_SCALAR_KEYS = ("width",)
PERCENT_SUFFIX = "%"


def clean_key(schema_key: str) -> str:
    """Returns a jval schema key without its optional/typed markers."""
    return schema_key.lstrip("?*")


def validate_element(element: dict[str, Any], element_type: str):
    """
    Validates an element of a card against a spec, raising an exception
    if it does not meet the spec.

    A gradient fill color is validated against GRADIENT_SPEC with a 'color'
    context and excluded from the main validation, because jval specs cannot
    express a plain-color-or-dict union for the same key.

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
    if isinstance(element.get("color"), dict):
        validate({"color": element["color"]}, {"*color": GRADIENT_SPEC})
        element = {key: value for key, value in element.items() if key != "color"}
        spec = {
            key: value for key, value in spec.items() if clean_key(key) != "color"
        }
    validate(element, spec)
    _validate_geometry(element, element_type)


def _validate_geometry(element: dict[str, Any], element_type: str):
    """Checks that geometry coordinate lists have their expected lengths."""
    for key, length in PAIR_LENGTH_RULES.get(element_type, {}).items():
        value = element.get(key)
        if isinstance(value, list) and len(value) != length:
            raise ValueError(
                f"Validation error at '{key}': "
                f"expected {length} values for key '{key}'"
            )
    shadow = element.get("shadow")
    if isinstance(shadow, dict):
        offset = shadow.get("offset")
        if isinstance(offset, list) and len(offset) != 2:
            raise ValueError(
                "Validation error at 'shadow.offset': "
                "expected 2 values for key 'offset'"
            )
    points = element.get("points")
    if isinstance(points, list):
        for index, point in enumerate(points):
            if isinstance(point, list) and len(point) != 2:
                raise ValueError(
                    f"Validation error at 'points[{index}]': "
                    "expected 2 values for key 'points'"
                )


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
    elements = card["elements"]
    if not isinstance(elements, list):
        raise ValueError(
            "Validation error at 'elements': expected a list for key 'elements'"
        )
    for element in elements:
        if not isinstance(element, dict):
            raise ValueError(
                "Validation error at 'elements': "
                "expected a dict for key 'elements'"
            )
        validate_element(element, element["type"])


SCALABLE_SCALAR_KEYS = (
    "radius", "font_size", "line_spacing", "letter_spacing",
    "corner_radius", "outline_width", "stroke_width", "thickness", "blur",
)
SCALABLE_PAIR_KEYS = ("size", "offset", "end")
GEOMETRY_FILTER_KEYS = (
    "crop_top", "crop_bottom", "crop_left", "crop_right", "resize",
    "rounded_corners",
)
PIXEL_SCALAR_KEYS = (
    "radius", "font_size", "line_spacing", "letter_spacing",
    "corner_radius", "outline_width", "stroke_width", "thickness",
)
PIXEL_LIST_KEYS = ("position", "size", "points", "end")
PIXEL_FILTER_SCALAR_KEYS = (
    "crop_top", "crop_bottom", "crop_left", "crop_right", "rotate",
    "rounded_corners",
)
PIXEL_FILTER_LIST_KEYS = ("crop_box", "resize")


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
    for key in ("width", "height"):
        if isinstance(card.get(key), (int, float)):
            card[key] = _scale_value(card[key], scale)
    elements = card.get("elements")
    if isinstance(elements, list):
        for element in elements:
            if not isinstance(element, dict):
                continue
            scale_element(element, scale)
    return card


def scale_element(element: dict[str, Any], scale: float) -> None:
    """Scales the geometric values of one element in place."""
    if isinstance(element.get("position"), (list, tuple)):
        element["position"] = _scale_components(element["position"], scale)
    if isinstance(element.get("points"), list):
        element["points"] = [
            _scale_components(point, scale)
            if isinstance(point, (list, tuple))
            else point
            for point in element["points"]
        ]
    for key in SCALABLE_PAIR_KEYS:
        if isinstance(element.get(key), (list, tuple)):
            element[key] = _scale_components(element[key], scale)
    for key in SCALABLE_SCALAR_KEYS:
        if key in element:
            element[key] = _scale_value(element[key], scale)
    shadow = element.get("shadow")
    if isinstance(shadow, dict):
        if isinstance(shadow.get("offset"), (list, tuple)):
            shadow["offset"] = _scale_components(shadow["offset"], scale)
        if "blur" in shadow:
            shadow["blur"] = _scale_value(shadow["blur"], scale)
    if isinstance(element.get("filters"), dict):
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
    normalize colors and gradient paints, resolve percentage geometry values
    to pixels, and normalize font and overflow aliases to their canonical
    forms.

    Values with an unexpected shape are left untouched so validate_card
    reports them as standard jval validation errors.

    Args:
        card (Dict[str, Any]): The card.

    Return:
        Dict[str, Any]: The transformed card with all automatic casts applied.
    """
    if not isinstance(card, dict):
        raise ValueError("Card specification must be a mapping")
    card = transform_colors(card)
    card = resolve_percentages(card)
    elements = card.get("elements")
    if isinstance(elements, list):
        for element in elements:
            if not isinstance(element, dict):
                continue
            if "gradient" in element:
                raise ValueError(
                    "The 'gradient' element property is no longer supported. "
                    "Set 'color' to a gradient object instead: "
                    "color: {gradient: linear|radial, from: <color>, to: <color>}"
                )
            transform_aliases(element)
            if element.get("type") == "text" and "text" in element:
                element["text"] = transform_text(element["text"])

    return card


def normalize_pixels(card: dict[str, Any]) -> dict[str, Any]:
    """
    Rounds resolved pixel geometry in the card to whole pixels.

    Percentages and uniform scaling can turn coordinates into fractional
    values, while Pillow drawing and compositing require whole pixels. This
    pass rounds canvas dimensions, element positions, sizes, points, shadow
    offsets and other pixel geometry once, before validation and rendering.
    Values with an unexpected shape are left untouched for validation to
    report.

    Args:
        card (Dict[str, Any]): The card with percentages already resolved.

    Return:
        Dict[str, Any]: The card with pixel geometry rounded to integers.
    """
    if not isinstance(card, dict):
        return card
    for key in ("width", "height"):
        if key in card:
            card[key] = _round_pixel_value(card[key])
    elements = card.get("elements")
    if not isinstance(elements, list):
        return card
    for element in elements:
        if not isinstance(element, dict):
            continue
        for key in PIXEL_SCALAR_KEYS:
            if key in element:
                element[key] = _round_pixel_value(element[key])
        for key in PIXEL_LIST_KEYS:
            if key in element:
                element[key] = _round_pixel_sequence(element[key])
        shadow = element.get("shadow")
        if isinstance(shadow, dict) and "offset" in shadow:
            shadow["offset"] = _round_pixel_sequence(shadow["offset"])
        filters = element.get("filters")
        if isinstance(filters, dict):
            for key in PIXEL_FILTER_SCALAR_KEYS:
                if key in filters:
                    filters[key] = _round_pixel_value(filters[key])
            for key in PIXEL_FILTER_LIST_KEYS:
                if key in filters:
                    filters[key] = _round_pixel_sequence(filters[key])
    return card


def _round_pixel_sequence(value: Any) -> Any:
    """Rounds every numeric value in a possibly nested pixel sequence."""
    if not isinstance(value, (list, tuple)):
        return value
    return [_round_pixel_sequence(item) for item in value]


def _round_pixel_value(value: Any) -> Any:
    """Rounds one finite numeric pixel value to the nearest integer."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    if isinstance(value, float) and not math.isfinite(value):
        return value
    return round(value)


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
    """Normalizes every color and gradient paint in the card."""
    if "background_color" in card:
        card["background_color"] = _normalize_color(card["background_color"])
    elements = card.get("elements")
    if not isinstance(elements, list):
        return card
    for element in elements:
        if not isinstance(element, dict):
            continue
        for key in ("color", "stroke_color", "outline_color"):
            if key in element:
                element[key] = _normalize_color(element[key])
        shadow = element.get("shadow")
        if isinstance(shadow, dict) and "color" in shadow:
            shadow["color"] = _normalize_color(shadow["color"])
    return card


def _normalize_color(value: Any) -> Any:
    """
    Parses a color value and returns it as an [r, g, b, a] list.

    A dict is a gradient paint: its type is checked and its from/to colors are
    normalized. Values of any other unexpected type are returned unchanged, so
    validate_card reports them as jval errors.
    """
    if isinstance(value, dict):
        return _normalize_gradient(value)
    if not isinstance(value, (list, tuple, str)):
        return value
    return list(parse_color(value))


def _normalize_gradient(paint: dict[str, Any]) -> dict[str, Any]:
    """Normalizes a gradient paint: checks its type and color stops."""
    gradient_type = paint.get("gradient")
    if gradient_type not in GRADIENT_TYPES:
        raise ValueError(
            f"Invalid gradient type: {gradient_type!r}. "
            f"Expected one of {', '.join(GRADIENT_TYPES)}."
        )
    normalized = {"gradient": gradient_type}
    for key in ("from", "to"):
        if key in paint:
            normalized[key] = _normalize_color(paint[key])
    if "angle" in paint:
        normalized["angle"] = paint["angle"]
    return normalized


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
    canvas_size = (card.get("width"), card.get("height"))
    if not all(isinstance(value, (int, float)) for value in canvas_size):
        return card
    elements = card.get("elements")
    if not isinstance(elements, list):
        return card
    for element in elements:
        if not isinstance(element, dict):
            continue
        for key in AXIS_PAIR_KEYS:
            if key in element:
                element[key] = _resolve_axis_pair(element[key], canvas_size)
        for key in AXIS_SCALAR_KEYS:
            if key in element:
                element[key] = _resolve_scalar(element[key], canvas_size[0])
        points = element.get("points")
        if isinstance(points, list):
            element["points"] = [
                _resolve_axis_pair(point, canvas_size) for point in points
            ]
        shadow = element.get("shadow")
        if isinstance(shadow, dict) and "offset" in shadow:
            shadow["offset"] = _resolve_axis_pair(shadow["offset"], canvas_size)
    return card


def _resolve_axis_pair(value: Any, canvas_size: tuple[int, int]) -> Any:
    """Resolves a coordinate list against the canvas size (x, y alternating)."""
    if not isinstance(value, (list, tuple)):
        return value
    return [
        _resolve_scalar(component, canvas_size[index % 2])
        for index, component in enumerate(value)
    ]


def _resolve_scalar(value: Any, reference: int) -> Any:
    """Resolves one geometry value against a reference dimension."""
    if isinstance(value, str) and value.strip().endswith(PERCENT_SUFFIX):
        try:
            percentage = float(value.strip().removesuffix(PERCENT_SUFFIX))
        except ValueError:
            return value
        return percentage / 100 * reference
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    return value
