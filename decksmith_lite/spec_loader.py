"""
This module loads card specifications from a file or from standard input.

Both YAML and JSON specifications are parsed with the same YAML parser,
because JSON is a subset of YAML.
"""

import sys
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

yaml_parser = YAML(typ="safe", pure=True)

STDIN_IDENTIFIER = "-"


def load_spec(spec_path: Path | None) -> tuple[dict[str, Any], Path]:
    """
    Loads a card specification from a YAML or JSON file, or from stdin.

    Args:
        spec_path (Optional[Path]): Path to the specification file.
            None or "-" reads the specification from stdin.

    Returns:
        Tuple[Dict[str, Any], Path]: The specification dictionary and the
            base path used to resolve relative paths of fonts and images.
            For stdin input, the base path is the current working directory.

    Raises:
        ValueError: If the specification is not valid YAML or JSON,
            or its root is not a mapping.
    """
    if spec_path is None or str(spec_path) == STDIN_IDENTIFIER:
        spec_text = sys.stdin.read()
        base_path = Path.cwd()
    else:
        spec_text = spec_path.read_text(encoding="utf-8")
        base_path = spec_path.resolve().parent

    try:
        spec = yaml_parser.load(spec_text)
    except YAMLError as exc:
        raise ValueError(f"Could not parse specification: {exc}") from exc

    if not isinstance(spec, dict):
        raise ValueError("The specification root must be a mapping of card properties")

    return spec, base_path
