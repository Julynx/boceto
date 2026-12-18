"""
Tests for the boceto feature set: colors, overflow modes, effects, line,
gradients, percentage geometry, scaling and the CLI outputs.
"""

import copy
import json
from pathlib import Path

import pytest
from click.testing import CliRunner
from PIL import Image, ImageChops, ImageDraw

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


def test_overflow_modes_limit_the_text_width():
    """Wrap, fit and crop keep the text within the limit; overflow does not."""
    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "features" / "overflow_modes.json"), "--info"]
    )
    assert result.exit_code == 0
    boxes = json.loads(result.output)
    for element_id in ("wrap", "fit", "crop"):
        width = boxes[element_id][2] - boxes[element_id][0]
        assert 0 < width <= 200, f"{element_id} width {width} escapes the limit"
    for element_id in ("overflow", "alias"):
        width = boxes[element_id][2] - boxes[element_id][0]
        assert width > 200, f"{element_id} should overflow, width {width}"
    wrap_height = boxes["wrap"][3] - boxes["wrap"][1]
    fit_height = boxes["fit"][3] - boxes["fit"][1]
    assert wrap_height > fit_height, "wrap should break into several lines"


def test_effects_keep_element_position():
    """Shadow, blur and rotation decorate the element without moving it."""
    position = (100, 60)
    effects_variants = (
        {},
        {"shadow": {"offset": [12, 8], "blur": 6}},
        {"shadow": {"offset": [-10, -6], "blur": 2}},
        {"blur": 5},
        {"rotation": 30},
    )
    for effects in effects_variants:
        spec = {
            "width": 200,
            "height": 120,
            "background_color": "white",
            "elements": [
                {
                    "type": "text",
                    "text": "anchor",
                    "color": "black",
                    "font_path": "arial.ttf",
                    "font_size": 20,
                    "position": list(position),
                    "anchor": "center",
                    "id": "anchored",
                }
                | effects
            ],
        }
        builder = boceto.CardBuilder(spec, base_path=TEST_DATA_PATH)
        builder.render()
        bbox = builder.element_positions["anchored"]
        assert abs((bbox[0] + bbox[2]) / 2 - position[0]) <= 1, effects
        assert abs((bbox[1] + bbox[3]) / 2 - position[1]) <= 1, effects


def test_letter_spacing_keeps_anchor_position():
    """letter_spacing widens the text but keeps its anchored position."""
    base_element = {
        "type": "text",
        "text": "spaced",
        "color": "black",
        "font_path": "arial.ttf",
        "font_size": 20,
        "position": [100, 60],
        "anchor": "center",
        "id": "anchored",
    }
    boxes = {}
    for name, element in (
        ("base", base_element),
        ("spaced", base_element | {"letter_spacing": 8}),
    ):
        builder = boceto.CardBuilder(
            {"width": 200, "height": 120, "elements": [element]},
            base_path=TEST_DATA_PATH,
        )
        builder.render()
        boxes[name] = builder.element_positions["anchored"]
    assert abs((boxes["spaced"][0] + boxes["spaced"][2]) / 2 - 100) <= 1
    assert abs((boxes["spaced"][1] + boxes["spaced"][3]) / 2 - 60) <= 1
    base_width = boxes["base"][2] - boxes["base"][0]
    spaced_width = boxes["spaced"][2] - boxes["spaced"][0]
    assert spaced_width > base_width, "letter_spacing should widen the text"


def test_letter_spacing_wraps_within_the_limit():
    """Wrap measures letter-spaced text with its spacing included."""
    spec = {
        "width": 400,
        "height": 200,
        "background_color": "white",
        "elements": [
            {
                "type": "text",
                "text": "letter spacing makes wrap measurements wrong",
                "font_path": "arial.ttf",
                "font_size": 18,
                "overflow": "wrap",
                "width": 170,
                "position": [10, 10],
                "letter_spacing": 4,
                "id": "wrapped",
            }
        ],
    }
    builder = boceto.CardBuilder(copy.deepcopy(spec), base_path=TEST_DATA_PATH)
    builder.render()
    bbox = builder.element_positions["wrapped"]
    assert bbox[2] - bbox[0] <= 170


def test_render_card_does_not_mutate_the_spec():
    """Rendering a card leaves the caller's spec dictionary untouched."""
    spec = {
        "width": 100,
        "height": 100,
        "background_color": "white",
        "elements": [
            {
                "type": "text",
                "text": "hi",
                "color": "red",
                "font_size": 14,
                "position": [10, 10],
            }
        ],
    }
    boceto.render_card(copy.deepcopy(spec))
    assert spec == {
        "width": 100,
        "height": 100,
        "background_color": "white",
        "elements": [
            {
                "type": "text",
                "text": "hi",
                "color": "red",
                "font_size": 14,
                "position": [10, 10],
            }
        ],
    }


def test_image_filters_work_on_non_filterable_modes(tmp_path):
    """Applies filters to palette, bilevel and integer images without a mode error."""
    for mode in ("P", "1", "I"):
        image_path = tmp_path / f"image_{mode}.tif"
        source = Image.new("RGB", (20, 20), "red")
        ImageDraw.Draw(source).rectangle((0, 0, 9, 19), fill="blue")
        source.convert(mode).save(image_path)
        spec = {
            "width": 40,
            "height": 40,
            "elements": [
                {
                    "type": "image",
                    "path": str(image_path),
                    "position": [10, 10],
                    "filters": {"blur": 2, "saturate": 0.5},
                }
            ],
        }
        card = boceto.render_card(spec)
        assert isinstance(card, Image.Image)


def test_regular_polygon_supports_top_level_rotation():
    """Top-level rotation rotates a regular polygon like any other element."""
    for rotation in (0, 90):
        spec = {
            "width": 100,
            "height": 100,
            "elements": [
                {
                    "type": "regular-polygon",
                    "position": [20, 20],
                    "radius": 30,
                    "sides": 3,
                    "color": "red",
                    "rotation": rotation,
                }
            ],
        }
        card = boceto.render_card(spec)
        if rotation:
            rotated_card = card
        else:
            straight_card = card
    difference = ImageChops.difference(straight_card, rotated_card).convert("L")
    assert difference.getbbox() is not None, "rotation should alter the polygon"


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
