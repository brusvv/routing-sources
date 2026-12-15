"""Load and validate versioned template manifests."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import ManifestError

_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_ALLOWED_TYPES = {"json", "yaml"}
_ALLOWED_VARIABLE_TYPES = {"string", "integer", "number", "boolean"}
_ALLOWED_VARIABLE_SOURCES = {"value", "source", "literal"}


@dataclass(frozen=True)
class Variable:
    name: str
    type: str
    required: bool = True
    default: Any = None
    description: str = ""
    source: str = "value"


@dataclass(frozen=True)
class TemplateManifest:
    id: str
    version: int
    name: str
    description: str
    target: str
    output: str
    template: str
    output_type: str
    variables: tuple[Variable, ...]
    required_paths: tuple[str, ...]
    required_tags: tuple[str, ...]


def _fail(message: str) -> None:
    raise ManifestError(message)


def load_manifest(path: Path) -> TemplateManifest:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        _fail(f"Cannot read manifest {path}: {exc}")

    if not isinstance(raw, dict):
        _fail(f"Manifest must be an object: {path}")

    template_id = raw.get("id")
    if not isinstance(template_id, str) or not _ID.fullmatch(template_id):
        _fail(f"Invalid manifest id in {path}")

    version = raw.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        _fail(f"Manifest {template_id}: version must be a positive integer")

    output_type = raw.get("output_type", "json")
    if output_type not in _ALLOWED_TYPES:
        _fail(f"Manifest {template_id}: unsupported output_type {output_type!r}")

    variables: list[Variable] = []
    variable_names: set[str] = set()
    for item in raw.get("variables", []):
        if not isinstance(item, dict):
            _fail(f"Manifest {template_id}: variable entries must be objects")
        name, kind = item.get("name"), item.get("type")
        if not isinstance(name, str) or not _ID.fullmatch(name):
            _fail(f"Manifest {template_id}: invalid variable name {name!r}")
        if name in variable_names:
            _fail(f"Manifest {template_id}: duplicate variable {name!r}")
        if kind not in _ALLOWED_VARIABLE_TYPES:
            _fail(f"Manifest {template_id}: unsupported type for {name!r}")
        source = item.get("source", "value")
        if source not in _ALLOWED_VARIABLE_SOURCES:
            _fail(f"Manifest {template_id}: unsupported source for {name!r}")
        required = item.get("required", True)
        if not isinstance(required, bool):
            _fail(f"Manifest {template_id}: required for {name!r} must be boolean")
        default = item.get("default")
        if default is not None:
            valid_default = (
                (kind == "string" and isinstance(default, str))
                or (kind == "boolean" and isinstance(default, bool))
                or (
                    kind == "integer"
                    and isinstance(default, int)
                    and not isinstance(default, bool)
                )
                or (
                    kind == "number"
                    and isinstance(default, (int, float))
                    and not isinstance(default, bool)
                )
            )
            if not valid_default:
                _fail(f"Manifest {template_id}: default for {name!r} must have type {kind}")
        variables.append(
            Variable(
                name=name,
                type=kind,
                required=required,
                default=default,
                description=str(item.get("description", "")),
                source=source,
            )
        )
        variable_names.add(name)

    for key in ("name", "target", "output", "template"):
        if not isinstance(raw.get(key), str) or not raw[key]:
            _fail(f"Manifest {template_id}: {key} must be a non-empty string")
    if not isinstance(raw.get("variables", []), list):
        _fail(f"Manifest {template_id}: variables must be a list")

    for key in ("required_paths", "required_tags"):
        if not isinstance(raw.get(key, []), list) or not all(
            isinstance(value, str) and value for value in raw.get(key, [])
        ):
            _fail(f"Manifest {template_id}: {key} must be a list of non-empty strings")

    return TemplateManifest(
        id=template_id,
        version=version,
        name=raw["name"],
        description=str(raw.get("description", "")),
        target=raw["target"],
        output=raw["output"],
        template=raw["template"],
        output_type=output_type,
        variables=tuple(variables),
        required_paths=tuple(raw.get("required_paths", [])),
        required_tags=tuple(raw.get("required_tags", [])),
    )


def discover_manifests(root: Path) -> list[tuple[Path, TemplateManifest]]:
    result: list[tuple[Path, TemplateManifest]] = []
    ids: set[str] = set()
    paths = sorted(set(root.glob("**/manifest.json")) | set(root.glob("**/*.manifest.json")))
    for path in paths:
        manifest = load_manifest(path)
        if manifest.id in ids:
            _fail(f"Duplicate template id: {manifest.id}")
        ids.add(manifest.id)
        result.append((path, manifest))
    return result
