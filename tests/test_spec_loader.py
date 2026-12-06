"""
Unit tests for the specification loader.
"""

import json
from pathlib import Path

import pytest

from decksmith_lite.spec_loader import load_spec

TEST_DATA_PATH = Path(__file__).parent / "data"


def test_loads_yaml_file():
    """Test that a YAML file is parsed into a specification dictionary."""
    spec_path = TEST_DATA_PATH / "invalid_syntax.yaml"
    with pytest.raises(ValueError):
        load_spec(spec_path)


def test_loads_json_file():
    """Test that a JSON file is parsed into a specification dictionary."""
    spec_path = TEST_DATA_PATH / "unknown_type.json"

    spec, base_path = load_spec(spec_path)

    assert spec == json.loads(spec_path.read_text(encoding="utf-8"))
    assert base_path == spec_path.parent.resolve()


def test_loads_spec_from_stdin(monkeypatch):
    """Test that a specification is read from stdin when no path is given."""
    spec_text = '{"width": 50, "height": 50, "elements": []}'
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO(spec_text))

    spec, base_path = load_spec(None)

    assert spec == {"width": 50, "height": 50, "elements": []}
    assert base_path == Path.cwd()


def test_rejects_non_mapping_root():
    """Test that a specification whose root is not a mapping is rejected."""
    spec_path = TEST_DATA_PATH / "not_a_mapping.yaml"

    with pytest.raises(ValueError, match="must be a mapping"):
        load_spec(spec_path)
