"""
Tests for the boceto feature set: colors, overflow modes, effects, line,
gradients, percentage geometry, scaling and the CLI outputs.
"""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner
from PIL import Image

import boceto
from boceto.colors import parse_color
from boceto.main import cli
from boceto.validate import normalize_overflow, transform_card, validate_card
from tests.utils import compare_images

TEST_DATA_PATH = Path(__file__).parent / "data"
TEST_EXPECTED_PATH = Path(__file__).parent / "expected"
TEST_OUTPUT_PATH = Path(__file__).parent / "output"
IMAGE_DIFF_THRESHOLD = 0.005


def render_spec(spec_name: str, output_name: str, extra_args: list[str] | None = None):
    """Renders a test specification with the CLI and returns the output path."""
    output_path = TEST_OUTPUT_PATH / output_name
    result = CliRunner().invoke(
        cli,
        [str(TEST_DATA_PATH / "features" / spec_name), "--output", str(output_path)]
        + (extra_args or []),
    )
    assert result.exit_code == 0, result.output
    return output_path


def assert_images_match(actual_path: Path, expected_path: Path):
    """Asserts that two images match within the defined threshold."""
    max_diff, avg_diff, percent_diff = compare_images(actual_path, expected_path)
    assert percent_diff <= IMAGE_DIFF_THRESHOLD, (
        f"Image difference {percent_diff:.4f}% exceeds threshold. "
        f"Max diff: {max_diff}, Avg diff: {avg_diff:.4f}."
    )


def test_hex_and_named_colors():
    """Parses hex, named and component colors into RGBA tuples."""
    assert parse_color("#101622") == (16, 22, 34, 255)
    assert parse_color("#101622cc") == (16, 22, 34, 204)
    assert parse_color("#fff") == (255, 255, 255, 255)
    assert parse_color("white") == (255, 255, 255, 255)
    assert parse_color("transparent") == (0, 0, 0, 0)
    assert parse_color([1, 2, 3]) == (1, 2, 3, 255)
    assert parse_color([1, 2, 3, 4]) == (1, 2, 3, 4)
    with pytest.raises(ValueError):
        parse_color("not-a-color")
    with pytest.raises(ValueError):
        parse_color([300, 0, 0])


def test_transform_normalizes_colors_and_aliases():
    """Normalizes colors, font paths and overflow aliases before validation."""
    card = {
        "width": 100,
        "height": 100,
        "background_color": "#101622",
        "elements": [
            {
                "type": "text",
                "text": "x",
                "color": "red",
                "font_path": "a.ttf",
                "overflow": True,
                "position": ["50%", "50%"],
                "width": "25%",
            },
            {
                "type": "line",
                "position": [10, 20, "50%", "25%"],
                "color": "#ff000080",
            },
        ],
    }
    transformed = transform_card(card)
    validate_card(transformed)
    text_element = transformed["elements"][0]
    assert text_element["color"] == [255, 0, 0, 255]
    assert text_element["font_path"] == ["a.ttf"]
    assert text_element["overflow"] == "overflow"
    assert text_element["position"] == [50.0, 50.0]
    assert text_element["width"] == 25.0
    line_element = transformed["elements"][1]
    assert line_element["position"] == [10.0, 20.0, 50.0, 25.0]
    assert line_element["color"] == [255, 0, 0, 128]


def test_normalize_overflow_aliases():
    """Maps overflow aliases to their canonical modes."""
    assert normalize_overflow(True) == "overflow"
    assert normalize_overflow(1) == "overflow"
    assert normalize_overflow("yes") == "overflow"
    assert normalize_overflow(False) == "crop"
    assert normalize_overflow(0) == "crop"
    assert normalize_overflow("no") == "crop"
    assert normalize_overflow("fit") == "fit"
    with pytest.raises(ValueError):
        normalize_overflow("nonsense")


def test_overflow_modes_render():
    """Renders every overflow mode against its visual baseline."""
    output_path = render_spec("overflow_modes.json", "overflow_modes.png")
    assert_images_match(output_path, TEST_EXPECTED_PATH / "features_overflow_modes.png")


def test_all_features_render():
    """Renders the composite feature card against its visual baseline."""
    output_path = render_spec("all_features.json", "all_features.png")
    assert_images_match(output_path, TEST_EXPECTED_PATH / "features_all.png")


def test_library_api_renders_card():
    """Renders a card through the public library function."""
    card = boceto.render_card(
        {
            "width": 100,
            "height": 50,
            "background_color": "#ff8800",
            "elements": [
                {
                    "type": "text",
                    "text": "lib",
                    "color": "white",
                    "font_size": 20,
                    "position": ["50%", "50%"],
                    "anchor": "center",
                }
            ],
        }
    )
    assert isinstance(card, Image.Image)
    assert card.size == (100, 50)
    assert card.getpixel((50, 25)) == (255, 255, 255, 255)


def test_scale_cli_renders_larger_card():
    """Scales the canvas, geometry and fonts by the scale factor."""
    output_path = render_spec("all_features.json", "scaled.png", ["--scale", "2"])
    assert Image.open(output_path).size == (1400, 840)


def test_info_cli_prints_bounding_boxes():
    """Prints element bounding boxes as JSON."""
    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "features" / "overflow_modes.json"), "--info"]
    )
    assert result.exit_code == 0
    boxes = json.loads(result.output)
    assert set(boxes) == {"wrap", "fit", "crop", "overflow", "alias"}
    for bbox in boxes.values():
        assert len(bbox) == 4
        assert bbox[0] <= bbox[2] and bbox[1] <= bbox[3]


def test_debug_cli_draws_overlay():
    """Draws bounding box outlines over the rendered card."""
    output_path = render_spec("all_features.json", "debug.png", ["--debug"])
    plain_path = render_spec("all_features.json", "plain.png")
    _max_diff, _avg_diff, percent_diff = compare_images(output_path, plain_path)
    assert percent_diff > 0, "Debug overlay should alter the rendered image"


def test_schema_cli_prints_json_schema():
    """Prints a valid JSON Schema document for card specifications."""
    result = CliRunner().invoke(cli, ["--schema"])
    assert result.exit_code == 0
    schema = json.loads(result.output)
    assert schema["$schema"].startswith("http")
    assert "elements" in schema["properties"]
    element_schemas = schema["properties"]["elements"]["items"]["anyOf"]
    types = {
        element_schema["properties"]["type"]["enum"][0]
        for element_schema in element_schemas
    }
    assert types == {
        "text",
        "image",
        "circle",
        "ellipse",
        "line",
        "polygon",
        "regular-polygon",
        "rectangle",
    }


def test_unknown_filter_fails_loudly():
    """Rejects unknown image filter names with a clear error."""
    card = {
        "width": 50,
        "height": 50,
        "elements": [
            {
                "type": "image",
                "path": "example.webp",
                "filters": {"saturate_typo": 1},
            }
        ],
    }
    with pytest.raises(ValueError, match="saturate_typo"):
        boceto.render_card(card, base_path=TEST_DATA_PATH / "features")


def test_fit_requires_width():
    """Rejects fit and crop overflow modes without a width limit."""
    card = {
        "width": 50,
        "height": 50,
        "elements": [
            {"type": "text", "text": "x", "overflow": "fit"}
        ],
    }
    with pytest.raises(ValueError, match="width"):
        boceto.render_card(card)
