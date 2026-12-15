import json
from pathlib import Path

import pytest

from routing_sources.errors import ManifestError
from routing_sources.manifest import (
    discover_manifests,
    load_manifest,
)


def write_manifest(path: Path, **overrides):
    data = {
        "id": "test-template",
        "version": 1,
        "name": "Test",
        "target": "xray",
        "output_type": "json",
        "template": "templates/xray/test.json",
        "output": "dist/test.json",
        "variables": [],
    }
    data.update(overrides)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_rejects_duplicate_variable_names(tmp_path: Path):
    path = tmp_path / "manifest.json"
    write_manifest(path, variables=[
        {"name": "tag", "type": "string"},
        {"name": "tag", "type": "string"},
    ])
    with pytest.raises(ManifestError, match="duplicate variable"):
        load_manifest(path)


def test_rejects_unknown_output_type(tmp_path: Path):
    path = tmp_path / "manifest.json"
    write_manifest(path, output_type="toml")
    with pytest.raises(ManifestError, match="unsupported output_type"):
        load_manifest(path)


def test_rejects_duplicate_template_ids(tmp_path: Path):
    write_manifest(tmp_path / "a" / "manifest.json")
    write_manifest(tmp_path / "b" / "manifest.json")
    with pytest.raises(ManifestError, match="Duplicate template id"):
        discover_manifests(tmp_path)


def test_accepts_yaml_output_type(tmp_path: Path):
    path = tmp_path / "manifest.json"
    write_manifest(path, output_type="yaml")
    assert load_manifest(path).output_type == "yaml"
