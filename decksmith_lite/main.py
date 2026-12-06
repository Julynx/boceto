"""
This module provides the command-line interface for rendering a single card.

The specification is read from a file or from stdin, and the rendered image
is either written to a file or streamed to stdout as image bytes.
"""

import sys
import traceback
from io import BytesIO
from pathlib import Path

import click
from PIL import Image

from decksmith_lite import __version__
from decksmith_lite.card_builder import CardBuilder
from decksmith_lite.logger import logger
from decksmith_lite.spec_loader import STDIN_IDENTIFIER, load_spec

DEFAULT_STDOUT_FORMAT = "png"


def resolve_format(output_path: Path | None, image_format: str) -> str:
    """
    Determines the image format for saving the rendered card.

    Args:
        output_path (Optional[Path]): Output file path, whose extension
            determines the format. None means writing to stdout.
        image_format (str): Image format used when writing to stdout.

    Returns:
        str: A Pillow image format identifier, e.g. "PNG".

    Raises:
        ValueError: If the file extension is missing or not supported.
    """
    if output_path is None:
        return image_format.upper()

    suffix = output_path.suffix
    registered_extensions = {
        extension.lower(): format_name
        for extension, format_name in Image.registered_extensions().items()
    }
    if suffix.lower() not in registered_extensions:
        supported = ", ".join(
            extension for extension in sorted(registered_extensions) if extension
        )
        raise ValueError(
            f"Unknown image extension '{suffix}'. Supported extensions: {supported}"
        )
    return registered_extensions[suffix.lower()]


def save_image(card: Image.Image, output_path: Path | None, image_format: str):
    """
    Saves the rendered card to a file or writes its bytes to stdout.

    Args:
        card (Image.Image): The rendered card image.
        output_path (Optional[Path]): Output file path. None writes to stdout.
        image_format (str): Pillow image format identifier, e.g. "PNG".
    """
    if output_path is None:
        stream = BytesIO()
        card.save(stream, format=image_format)
        stdout = sys.stdout.buffer
        stdout.write(stream.getvalue())
        stdout.flush()
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    card.save(output_path, format=image_format)
    logger.info("(✔) Card saved to %s", output_path)


def resolve_spec_path(spec: str) -> Path | None:
    """
    Resolves the SPEC argument to a file path, or None for stdin.

    Args:
        spec (str): Path to the specification file, or "-".

    Returns:
        Optional[Path]: The specification file path, or None when the
            specification must be read from stdin.

    Raises:
        click.UsageError: If the specification file does not exist.
    """
    if spec == STDIN_IDENTIFIER:
        return None
    spec_path = Path(spec)
    if not spec_path.is_file():
        raise click.UsageError(f"Specification file not found: '{spec}'")
    return spec_path


def render_command(spec: str, output: Path | None, image_format: str):
    """
    Renders the card described by the specification and saves it.

    Args:
        spec (str): Path to the specification file, or "-".
        output (Path | None): Output file path. None writes to stdout.
        image_format (str): Pillow image format identifier, e.g. "PNG".
    """
    try:
        card_spec, base_path = load_spec(resolve_spec_path(spec))
        card = CardBuilder(card_spec, base_path).render()
        save_format = resolve_format(output, image_format)
        save_image(card, output, save_format)
    except click.UsageError:
        raise
    except Exception as exc:
        logger.error("(x) Error rendering card:\n%s", traceback.format_exc())
        click.echo(f"(x) {exc}", err=True)
        sys.exit(1)


@click.command(context_settings={"show_default": True})
@click.argument("spec", default=STDIN_IDENTIFIER)
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Save the image to this file instead of writing it to stdout.",
)
@click.option(
    "--format",
    "image_format",
    default=DEFAULT_STDOUT_FORMAT,
    help="Image format used when writing to stdout.",
)
@click.version_option(version=__version__)
def cli(spec: str, output: Path | None, image_format: str):
    """Render a single card image from a YAML or JSON specification.

    SPEC is the path to the specification file. Omit SPEC or use "-"
    to read the specification from stdin.
    """
    render_command(spec, output, image_format)
