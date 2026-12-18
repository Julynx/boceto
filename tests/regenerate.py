"""
This module regenerates the expected images for the regression tests.

Run from the project root:

    uv run python -m tests.regenerate

The expected images depend on font metrics of the system fonts and the
bundled rendering libraries. Re-run this command after an environment
change deliberately alters the rendering, and commit the new baselines.
"""

from pathlib import Path

from click.testing import CliRunner

from boceto.main import cli

DATA_PATH = Path(__file__).parent / "data"
EXPECTED_PATH = Path(__file__).parent / "expected"

REGRESSION_SPECS = [
    ("single_card.json", "single_card_1.png"),
    ("shapes.json", "shapes_card_1.png"),
    ("comprehensive.json", "comprehensive_card_1.png"),
    ("transparency_test.json", "transparency_card_1.png"),
    ("text_transparency_test.json", "text_transparency_card_1.png"),
    ("opacity_test.json", "opacity_card_1.png"),
    ("features/all_features.json", "features_all.png"),
    ("features/overflow_modes.json", "features_overflow_modes.png"),
]


def regenerate_expected_images():
    """Renders every regression specification into the expected images directory."""
    runner = CliRunner()
    for spec_name, expected_name in REGRESSION_SPECS:
        result = runner.invoke(
            cli,
            [
                str(DATA_PATH / spec_name),
                "--output",
                str(EXPECTED_PATH / expected_name),
            ],
        )
        if result.exit_code != 0:
            message = result.stderr_bytes.decode("utf-8", errors="replace")
            raise SystemExit(f"Failed to render {spec_name}: {message}")


if __name__ == "__main__":
    regenerate_expected_images()
