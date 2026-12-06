"""
End-to-end tests for the command-line interface.
"""

import json
import shutil
from io import BytesIO
from pathlib import Path

import pytest
from click.testing import CliRunner
from PIL import Image

from decksmith_lite.main import cli
from tests.utils import compare_images

TEST_DATA_PATH = Path(__file__).parent / "data"
TEST_EXPECTED_PATH = Path(__file__).parent / "expected"
TEST_OUTPUT_PATH = Path(__file__).parent / "output"

IMAGE_DIFF_THRESHOLD = 0.005


def assert_images_match(actual_path: Path, expected_path: Path):
    """
    Asserts that two images match within the defined threshold.

    NOTE: If this test fails, DO NOT update the expected output image unless
    you are absolutely certain that the visual change is intended and correct.
    Instead, fix the code to match the expected output.
    """
    assert actual_path.exists(), f"Output file {actual_path} does not exist."
    assert expected_path.exists(), f"Expected file {expected_path} does not exist."

    max_diff, avg_diff, percent_diff = compare_images(actual_path, expected_path)

    assert percent_diff <= IMAGE_DIFF_THRESHOLD, (
        f"Image difference {percent_diff:.4f}% "
        f"exceeds threshold {IMAGE_DIFF_THRESHOLD}%. "
        f"Max diff: {max_diff}, Avg diff: {avg_diff:.4f}. "
        "Please fix the code to match the expected output."
    )


@pytest.fixture
def output_path() -> Path:
    """Provides a fresh output directory for a test."""
    TEST_OUTPUT_PATH.mkdir(exist_ok=True)
    for entry in TEST_OUTPUT_PATH.iterdir():
        if entry.is_dir():
            shutil.rmtree(entry)
        else:
            entry.unlink()
    return TEST_OUTPUT_PATH


@pytest.mark.parametrize(
    "spec_name, expected_name",
    [
        ("single_card.json", "single_card_1.png"),
        ("shapes.json", "shapes_card_1.png"),
        ("comprehensive.json", "comprehensive_card_1.png"),
        ("transparency_test.json", "transparency_card_1.png"),
        ("text_transparency_test.json", "text_transparency_card_1.png"),
        ("opacity_test.json", "opacity_card_1.png"),
    ],
)
def test_renders_spec_to_file(spec_name, expected_name, output_path):
    """Test that each regression spec renders its expected image."""
    spec_path = TEST_DATA_PATH / spec_name
    card_path = output_path / "card.png"
    expected_path = TEST_EXPECTED_PATH / expected_name

    result = CliRunner().invoke(cli, [str(spec_path), "--output", str(card_path)])

    assert result.exit_code == 0, result.output
    assert_images_match(card_path, expected_path)


def test_renders_yaml_spec_to_stdout():
    """Test that a YAML spec piped as stdin produces PNG bytes on stdout."""
    spec_path = TEST_DATA_PATH / "shapes.json"

    result = CliRunner().invoke(cli, [], input=spec_path.read_text(encoding="utf-8"))

    assert result.exit_code == 0, result.stderr_bytes
    with Image.open(BytesIO(result.stdout_bytes)) as card:
        assert card.size == (2000, 2000)


def test_renders_json_spec_from_file(output_path):
    """Test that a JSON spec file renders like its YAML equivalent."""
    card_path = output_path / "card.png"
    expected_path = TEST_EXPECTED_PATH / "shapes_card_1.png"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "shapes.json"), "--output", str(card_path)]
    )

    assert result.exit_code == 0, result.output
    assert_images_match(card_path, expected_path)


def test_creates_missing_output_directory(output_path):
    """Test that a non-existent output directory is created."""
    card_path = output_path / "nested" / "card.png"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "shapes.json"), "--output", str(card_path)]
    )

    assert result.exit_code == 0, result.output
    assert card_path.exists()


def test_infers_format_from_output_extension(output_path):
    """Test that the output format is inferred from the file extension."""
    spec_path = TEST_DATA_PATH / "shapes.json"
    card_path = output_path / "card.webp"

    result = CliRunner().invoke(cli, [str(spec_path), "--output", str(card_path)])

    assert result.exit_code == 0, result.output
    with Image.open(card_path) as card:
        assert card.format == "WEBP"


def test_stdout_uses_requested_format():
    """Test that stdout honors the requested image format."""
    result = CliRunner().invoke(
        cli,
        ["--format", "bmp"],
        input=json.dumps({"width": 10, "height": 10, "elements": []}),
    )

    assert result.exit_code == 0, result.stderr_bytes
    with Image.open(BytesIO(result.stdout_bytes)) as card:
        assert card.format == "BMP"


def test_rejects_unknown_output_extension(output_path):
    """Test that an unsupported output extension fails with a clear error."""
    card_path = output_path / "card.unsupported"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "shapes.json"), "--output", str(card_path)]
    )

    assert result.exit_code == 1
    assert "Unknown image extension" in result.output


def test_rejects_unparseable_spec(output_path):
    """Test that a spec with invalid syntax fails with a parse error."""
    card_path = output_path / "card.png"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "invalid_syntax.yaml"), "--output", str(card_path)]
    )

    assert result.exit_code == 1
    assert "Could not parse specification" in result.output


def test_rejects_non_mapping_spec(output_path):
    """Test that a spec whose root is not a mapping fails."""
    card_path = output_path / "card.png"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "not_a_mapping.yaml"), "--output", str(card_path)]
    )

    assert result.exit_code == 1
    assert "must be a mapping" in result.output


def test_rejects_unknown_element_type(output_path):
    """Test that a spec with an unknown element type fails validation."""
    card_path = output_path / "card.png"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "unknown_type.json"), "--output", str(card_path)]
    )

    assert result.exit_code == 1


def test_rejects_missing_image(output_path):
    """Test that a spec referencing a missing image fails."""
    card_path = output_path / "card.png"

    result = CliRunner().invoke(
        cli, [str(TEST_DATA_PATH / "missing_image.json"), "--output", str(card_path)]
    )

    assert result.exit_code == 1
    assert "Image not found" in result.output


def test_rejects_nonexistent_spec_file():
    """Test that a non-existent spec file fails with a usage error."""
    result = CliRunner().invoke(cli, ["nonexistent_spec.yaml"])

    assert result.exit_code == 2


def test_help_shows_usage():
    """Test that --help shows usage information."""
    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert "SPEC" in result.output
    assert "--output" in result.output


def test_version_shows_version():
    """Test that --version shows the package version."""
    result = CliRunner().invoke(cli, ["--version"])

    assert result.exit_code == 0
    assert "version" in result.output
