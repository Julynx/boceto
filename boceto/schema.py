"""
JSON Schema generation for card specifications.

The jval schemas in boceto.validate are the single source of truth; this module
translates them into a standard JSON Schema draft-07 document so editors can
validate and autocomplete card specifications.
"""

from typing import Any

from boceto.validate import SPECS_FOR_TYPE

TYPE_TOKENS = {
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
}


def build_json_schema() -> dict[str, Any]:
    """
    Builds a JSON Schema (draft-07) for card specifications.

    Returns:
        Dict[str, Any]: The JSON Schema document.
    """
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "boceto card specification",
        "type": "object",
        "required": ["width", "height", "elements"],
        "properties": {
            "width": {"type": "integer"},
            "height": {"type": "integer"},
            "background_color": color_schema(),
            "id": {"type": "string"},
            "elements": {"type": "array", "items": element_schema()},
        },
        "additionalProperties": False,
    }


def element_schema() -> dict[str, Any]:
    """Builds the anyOf schema covering every supported element type."""
    return {
        "anyOf": [
            {
                "type": "object",
                "required": ["type", *required_of(spec)],
                "properties": {
                    **element_properties(spec),
                    "type": {"enum": [element_type]},
                },
                "additionalProperties": False,
            }
            for element_type, spec in SPECS_FOR_TYPE.items()
        ]
    }


def element_properties(spec: dict[str, Any]) -> dict[str, Any]:
    """Builds the properties map of one element schema, including shared keys."""
    properties = {
        "type": {"type": "string"},
        "id": {"type": "string"},
        "position": coordinate_schema(),
        "relative_to": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 2,
            "maxItems": 2,
        },
        "anchor": {"type": "string"},
        "opacity": {"type": "number"},
        "rotation": {"type": "number"},
        "blur": {"type": "number"},
        "shadow": shadow_schema(),
    }
    for key, value_spec in spec.items():
        properties[key.removeprefix("?*").removeprefix("*")] = value_schema(value_spec)
    if "color" in properties:
        properties["color"] = paint_schema()
    return properties


def required_of(spec: dict[str, Any]) -> list[str]:
    """Lists the required keys of one element schema."""
    return [key.removeprefix("*") for key in spec if not key.startswith("?")]


def value_schema(value_spec: Any) -> dict[str, Any]:
    """Translates one jval value spec into a JSON Schema fragment."""
    if isinstance(value_spec, dict):
        return object_schema(value_spec)
    if isinstance(value_spec, list) and value_spec:
        inner = value_spec[0]
        if isinstance(inner, (dict, list)):
            return {"type": "array", "items": value_schema(inner)}
        return {
            "type": ["array", "null"],
            "items": token_schema(inner),
        }
    return {}


def object_schema(spec_dict: dict[str, Any] | None) -> dict[str, Any]:
    """Translates a jval object spec into a JSON Schema object fragment."""
    if not spec_dict:
        return {"type": ["object", "null"]}
    return {
        "type": ["object", "null"],
        "properties": {
            key.removeprefix("?*").removeprefix("*"): value_schema(value)
            for key, value in spec_dict.items()
        },
        "required": [
            key.removeprefix("*")
            for key in spec_dict
            if not key.startswith("?")
        ],
    }


def token_schema(token: str) -> dict[str, Any]:
    """Translates a jval type token like '<?int>' into a schema fragment."""
    clean = token.removeprefix("<").removesuffix(">")
    nullable = clean.startswith("?")
    clean = clean.removeprefix("?")
    json_type = TYPE_TOKENS.get(clean, "string")
    schema: dict[str, Any] = {"type": json_type}
    if nullable:
        schema["type"] = [json_type, "null"]
    return schema


def coordinate_schema() -> dict[str, Any]:
    """Schema for a horizontal/vertical coordinate pair."""
    return {
        "type": "array",
        "items": {"type": ["number", "string"]},
        "minItems": 2,
        "maxItems": 2,
    }


def color_schema() -> dict[str, Any]:
    """Schema for a color: component list or CSS-style string."""
    return {
        "oneOf": [
            {
                "type": "array",
                "items": {"type": "integer", "minimum": 0, "maximum": 255},
                "minItems": 3,
                "maxItems": 4,
            },
            {"type": "string"},
        ]
    }


def paint_schema() -> dict[str, Any]:
    """Schema for a fill color: a plain color or a gradient object."""
    return {
        "oneOf": [
            color_schema(),
            {
                "type": "object",
                "properties": {
                    "gradient": {"enum": ["linear", "radial"]},
                    "from": color_schema(),
                    "to": color_schema(),
                    "angle": {"type": "number"},
                },
                "required": ["gradient", "from", "to"],
                "additionalProperties": False,
            },
        ]
    }


def shadow_schema() -> dict[str, Any]:
    """Schema for the shadow effect object."""
    return {
        "type": ["object", "null"],
        "properties": {
            "offset": coordinate_schema(),
            "blur": {"type": "number"},
            "color": color_schema(),
        },
        "additionalProperties": False,
    }
