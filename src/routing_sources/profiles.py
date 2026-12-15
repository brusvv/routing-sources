"""Multi-artifact build profiles for complete client routing bundles."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .builder import build_template
from .errors import BuildError, ManifestError
from .manifest import TemplateManifest

_PROFILE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_RESPONSE_TYPE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
_FEATURE_PRESET = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_DELIVERY_MODES = {"single-document", "sidecar-bundle", "multi-component"}


@dataclass(frozen=True, slots=True)
class ProfileArtifact:
    template_id: str
    path: str
    variables: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BuildProfile:
    id: str
    version: int
    name: str
    target: str
    artifacts: tuple[ProfileArtifact, ...]
    remnawave_response_types: tuple[str, ...] = ()
    client_agents: tuple[str, ...] = ()
    feature_preset: str | None = None
    delivery_mode: str = "multi-component"


@dataclass(frozen=True, slots=True)
class BuiltArtifact:
    path: str
    content: str


def _validate_artifact_path(value: Any, profile_id: str) -> str:
    if not isinstance(value, str) or not value:
        raise ManifestError(f"Profile {profile_id}: artifact path must be a non-empty string")
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ManifestError(f"Profile {profile_id}: unsafe artifact path: {value!r}")
    if "\\" in value or ":" in value or any(ord(char) < 32 for char in value):
        raise ManifestError(f"Profile {profile_id}: unsafe artifact path: {value!r}")
    return path.as_posix()


def _metadata_names(
    raw: Any,
    *,
    profile_id: str,
    field: str,
    response_types: bool = False,
) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ManifestError(f"Profile {profile_id}: {field} must be a list of strings")
    if not all(
        isinstance(value, str) and value and value == value.strip()
        for value in raw
    ):
        raise ManifestError(
            f"Profile {profile_id}: {field} must contain non-empty trimmed strings"
        )
    if response_types and not all(_RESPONSE_TYPE.fullmatch(value) for value in raw):
        raise ManifestError(
            f"Profile {profile_id}: {field} entries must be uppercase response-type IDs"
        )
    normalized = [value.casefold() for value in raw]
    if len(normalized) != len(set(normalized)):
        raise ManifestError(f"Profile {profile_id}: duplicate value in {field}")
    return tuple(raw)


def load_profile(path, manifests: dict[str, TemplateManifest]) -> BuildProfile:
    """Load a profile and validate all references against the template catalog."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"Cannot read profile {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ManifestError(f"Profile must be an object: {path}")

    profile_id = raw.get("id")
    if not isinstance(profile_id, str) or not _PROFILE_ID.fullmatch(profile_id):
        raise ManifestError(f"Invalid profile id in {path}")
    version = raw.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ManifestError(f"Profile {profile_id}: version must be a positive integer")
    for field in ("name", "target"):
        if not isinstance(raw.get(field), str) or not raw[field]:
            raise ManifestError(f"Profile {profile_id}: {field} must be a non-empty string")

    response_types = _metadata_names(
        raw.get("remnawave_response_types", []),
        profile_id=profile_id,
        field="remnawave_response_types",
        response_types=True,
    )
    client_agents = _metadata_names(
        raw.get("client_agents", []),
        profile_id=profile_id,
        field="client_agents",
    )
    feature_preset = raw.get("feature_preset")
    if feature_preset is not None and (
        not isinstance(feature_preset, str)
        or not _FEATURE_PRESET.fullmatch(feature_preset)
    ):
        raise ManifestError(
            f"Profile {profile_id}: feature_preset must be a lowercase preset ID"
        )
    delivery_mode = raw.get("delivery_mode")
    if delivery_mode not in _DELIVERY_MODES:
        raise ManifestError(
            f"Profile {profile_id}: delivery_mode must be one of "
            f"{', '.join(sorted(_DELIVERY_MODES))}"
        )

    raw_artifacts = raw.get("artifacts")
    if not isinstance(raw_artifacts, list) or not raw_artifacts:
        raise ManifestError(f"Profile {profile_id}: artifacts must be a non-empty list")

    artifacts: list[ProfileArtifact] = []
    seen_paths: set[str] = set()
    seen_templates: set[str] = set()
    for item in raw_artifacts:
        if not isinstance(item, dict):
            raise ManifestError(f"Profile {profile_id}: artifact entries must be objects")
        template_id = item.get("template_id")
        if not isinstance(template_id, str) or template_id not in manifests:
            raise ManifestError(
                f"Profile {profile_id}: unknown template_id {template_id!r}"
            )
        manifest = manifests[template_id]
        if manifest.target != raw["target"]:
            raise ManifestError(
                f"Profile {profile_id}: template {template_id} targets {manifest.target}, "
                f"expected {raw['target']}"
            )
        artifact_path = _validate_artifact_path(item.get("path"), profile_id)
        if any(
            artifact_path == existing
            or artifact_path.startswith(existing + "/")
            or existing.startswith(artifact_path + "/")
            for existing in seen_paths
        ):
            raise ManifestError(
                f"Profile {profile_id}: conflicting artifact path {artifact_path!r}"
            )
        if template_id in seen_templates:
            raise ManifestError(
                f"Profile {profile_id}: duplicate template reference {template_id!r}"
            )
        variable_names = item.get("variables", [])
        if not isinstance(variable_names, list) or not all(
            isinstance(name, str) and name for name in variable_names
        ):
            raise ManifestError(
                f"Profile {profile_id}: variables for {template_id} must be a list of names"
            )
        if len(variable_names) != len(set(variable_names)):
            raise ManifestError(
                f"Profile {profile_id}: duplicate variable reference for {template_id}"
            )
        declared = {variable.name for variable in manifest.variables}
        unknown = sorted(set(variable_names) - declared)
        if unknown:
            raise ManifestError(
                f"Profile {profile_id}: undeclared variable(s) for {template_id}: "
                f"{', '.join(unknown)}"
            )
        required = {
            variable.name
            for variable in manifest.variables
            if variable.required and variable.default is None
        }
        missing = sorted(required - set(variable_names))
        if missing:
            raise ManifestError(
                f"Profile {profile_id}: required variable(s) not mapped for {template_id}: "
                f"{', '.join(missing)}"
            )
        artifacts.append(
            ProfileArtifact(
                template_id=template_id,
                path=artifact_path,
                variables=tuple(variable_names),
            )
        )
        seen_paths.add(artifact_path)
        seen_templates.add(template_id)

    if delivery_mode == "single-document" and len(artifacts) != 1:
        raise ManifestError(
            f"Profile {profile_id}: single-document delivery requires exactly one artifact"
        )
    if delivery_mode == "sidecar-bundle" and len(artifacts) < 2:
        raise ManifestError(
            f"Profile {profile_id}: sidecar-bundle delivery requires a config and sidecar artifacts"
        )
    if delivery_mode == "multi-component" and len(artifacts) < 2:
        raise ManifestError(
            f"Profile {profile_id}: multi-component delivery requires at least two artifacts"
        )

    return BuildProfile(
        id=profile_id,
        version=version,
        name=raw["name"],
        target=raw["target"],
        artifacts=tuple(artifacts),
        remnawave_response_types=response_types,
        client_agents=client_agents,
        feature_preset=feature_preset,
        delivery_mode=delivery_mode,
    )


def discover_profiles(
    root, manifests: dict[str, TemplateManifest]
) -> list[tuple[Any, BuildProfile]]:
    """Load profiles in deterministic path order and reject duplicate IDs."""
    result: list[tuple[Any, BuildProfile]] = []
    seen: set[str] = set()
    for path in sorted(root.glob("**/*.json")):
        profile = load_profile(path, manifests)
        if profile.id in seen:
            raise ManifestError(f"Duplicate profile id: {profile.id}")
        seen.add(profile.id)
        result.append((path, profile))
    return result


def build_profile(
    profile: BuildProfile,
    manifests: dict[str, TemplateManifest],
    repo_root,
    supplied_variables: dict[str, Any] | None = None,
) -> list[BuiltArtifact]:
    """Build every profile artifact before returning any filesystem writes."""
    supplied = supplied_variables or {}
    allowed = {
        name for artifact in profile.artifacts for name in artifact.variables
    }
    unknown = sorted(set(supplied) - allowed)
    if unknown:
        raise BuildError(f"Unknown profile variable(s): {', '.join(unknown)}")

    built: list[BuiltArtifact] = []
    for artifact in profile.artifacts:
        manifest = manifests[artifact.template_id]
        variables = {
            name: supplied[name]
            for name in artifact.variables
            if name in supplied
        }
        document = build_template(repo_root, manifest, variables)
        if manifest.output_type == "yaml":
            rendered = yaml.safe_dump(
                document, allow_unicode=True, sort_keys=False
            )
        else:
            rendered = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
        built.append(BuiltArtifact(path=artifact.path, content=rendered))
    return built
