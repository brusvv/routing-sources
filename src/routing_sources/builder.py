"""Deterministic, safe template expansion."""

from __future__ import annotations

import ipaddress
import json
import re
from pathlib import Path
from typing import Any

import yaml

from .errors import BuildError, ValidationError
from .manifest import TemplateManifest
from .rules import (
    Matcher,
    SourceRule,
    parse_domain_line,
    parse_domain_source,
    parse_ip_line,
    parse_ip_source,
)

_INCLUDE = re.compile(r"^@include:([A-Za-z0-9_./-]+)(?:\|([a-z0-9_-]+)(?::([A-Za-z0-9_]+))?)?$")
_VARIABLE = re.compile(r"^\$\{([a-z0-9._-]+)\}$")
_REMNAWAVE_INSERTION_SENTINEL = "__ROUTING_SOURCES_REMNAWAVE_INSERTION_POINT__"
_REMNAWAVE_INSERTION_MARKER = re.compile(
    r"^(?P<key>\s*[A-Za-z0-9_-]+:\s*)#\s*LEAVE THIS LINE!\s*$",
    re.MULTILINE,
)


def _safe_repo_path(repo_root: Path, relative: str) -> Path:
    candidate = (repo_root / relative).resolve()
    root = repo_root.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise BuildError(f"Path escapes repository root: {relative}") from exc
    if not candidate.is_file():
        raise BuildError(f"Referenced file does not exist: {relative}")
    return candidate


def _coerce(value: Any, kind: str, name: str) -> Any:
    if kind == "string" and isinstance(value, str):
        return value
    if kind == "boolean" and isinstance(value, bool):
        return value
    if kind == "integer" and isinstance(value, int) and not isinstance(value, bool):
        return value
    if kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    raise BuildError(f"Variable {name!r} must have type {kind}")


def resolve_variables(manifest: TemplateManifest, supplied: dict[str, Any]) -> dict[str, Any]:
    declared = {item.name: item for item in manifest.variables}
    unknown = sorted(set(supplied) - set(declared))
    if unknown:
        raise BuildError(f"Unknown template variable(s): {', '.join(unknown)}")

    resolved: dict[str, Any] = {}
    missing: list[str] = []
    for name, spec in declared.items():
        if name in supplied:
            value = supplied[name]
        elif spec.default is not None:
            value = spec.default
        elif spec.required:
            missing.append(name)
            continue
        else:
            continue
        resolved[name] = _coerce(value, spec.type, name)
    if missing:
        raise BuildError(f"Missing required variable(s): {', '.join(missing)}")
    return resolved


def _read_include(
    repo_root: Path,
    relative: str,
    transform: str | None = None,
    transform_argument: str | None = None,
    variables: dict[str, Any] | None = None,
) -> list[Any]:
    source = _safe_repo_path(repo_root, relative)
    raw_text = source.read_text(encoding="utf-8")
    entries = [
        line.strip()
        for line in raw_text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if any(entry.startswith("@include:") for entry in entries):
        raise BuildError(f"Nested include markers are not supported in source list: {relative}")
    if any(entry.startswith("${") for entry in entries):
        raise BuildError(f"Template variables are not supported in source list: {relative}")
    if transform is None:
        return entries

    if transform == "xray-domain":
        return [rule.as_xray_domain() for rule in parse_domain_source(raw_text, relative)]
    if transform == "xray-ip":
        return [rule.as_xray_ip() for rule in parse_ip_source(raw_text, relative)]

    if transform == "stash-classical-domain":
        return [
            _stash_classical_domain_rule(rule)
            for rule in parse_domain_source(raw_text, relative)
        ]
    if transform == "stash-classical-ip":
        return [
            _stash_classical_ip_rule(rule)
            for rule in parse_ip_source(raw_text, relative)
        ]

    if transform in {"stash-rule-var", "stash-ip-var"}:
        if not transform_argument or variables is None or transform_argument not in variables:
            raise BuildError(
                f"Missing template variable for Stash source transform: {transform_argument!r}"
            )
        policy = _validate_policy_name(
            variables[transform_argument], f"Stash source transform {transform}"
        )
        if transform == "stash-rule-var":
            return [
                _stash_domain_route_rule(rule, policy)
                for rule in parse_domain_source(raw_text, relative)
            ]
        return [
            _stash_ip_route_rule(rule, policy)
            for rule in parse_ip_source(raw_text, relative)
        ]

    if transform.startswith("stash-rule-"):
        policy = _stash_policy(transform.removeprefix("stash-rule-"), transform)
        return [
            _stash_domain_route_rule(rule, policy)
            for rule in parse_domain_source(raw_text, relative)
        ]
    if transform.startswith("stash-ip-"):
        policy = _stash_policy(transform.removeprefix("stash-ip-"), transform)
        return [
            _stash_ip_route_rule(rule, policy)
            for rule in parse_ip_source(raw_text, relative)
        ]
    if transform == "mihomo-classical-domain":
        return [
            _mihomo_domain_rule_entry(rule)
            for rule in parse_domain_source(raw_text, relative)
        ]
    if transform == "mihomo-classical-ip":
        return [
            _mihomo_ip_rule_entry(rule)
            for rule in parse_ip_source(raw_text, relative)
        ]

    if transform.startswith("mihomo-rule-"):
        policy = transform.removeprefix("mihomo-rule-").upper()
        if policy not in {"DIRECT", "REJECT", "PROXY"}:
            raise BuildError(f"Unsupported Mihomo policy transform: {transform}")
        return [
            _mihomo_domain_rule(rule, policy)
            for rule in parse_domain_source(raw_text, relative)
        ]
    if transform.startswith("mihomo-ip-"):
        policy = transform.removeprefix("mihomo-ip-").upper()
        if policy not in {"DIRECT", "REJECT", "PROXY"}:
            raise BuildError(f"Unsupported Mihomo IP policy transform: {transform}")
        return [
            _mihomo_ip_rule_record(rule, policy)
            for rule in parse_ip_source(raw_text, relative)
        ]
    if transform == "singbox-source-domain":
        rules = parse_domain_source(raw_text, relative)
        record = _singbox_headless_domain_rule(rules)
        return [record] if record else []
    if transform == "singbox-source-ip":
        rules = parse_ip_source(raw_text, relative)
        record = _singbox_headless_ip_rule(rules)
        return [record] if record else []

    if transform == "singbox-domain-var":
        if not transform_argument or variables is None or transform_argument not in variables:
            raise BuildError(
                f"Missing template variable for sing-box source transform: {transform_argument!r}"
            )
        outbound = variables[transform_argument]
        if not isinstance(outbound, str):
            raise BuildError(
                f"sing-box outbound variable {transform_argument!r} must be a string"
            )
        return _singbox_domain_records(
            parse_domain_source(raw_text, relative), outbound, relative
        )
    if transform == "singbox-ip-var":
        if not transform_argument or variables is None or transform_argument not in variables:
            raise BuildError(
                f"Missing template variable for sing-box source transform: {transform_argument!r}"
            )
        outbound = variables[transform_argument]
        if not isinstance(outbound, str):
            raise BuildError(
                f"sing-box outbound variable {transform_argument!r} must be a string"
            )
        return _singbox_ip_records(parse_ip_source(raw_text, relative), outbound, relative)
    if transform_argument is not None:
        raise BuildError(
            f"Transform {transform!r} does not accept a variable argument"
        )
    if transform.startswith("singbox-domain-"):
        outbound = transform.removeprefix("singbox-domain-")
        return _singbox_domain_records(
            parse_domain_source(raw_text, relative), outbound, relative
        )
    if transform.startswith("singbox-ip-"):
        outbound = transform.removeprefix("singbox-ip-")
        return _singbox_ip_records(parse_ip_source(raw_text, relative), outbound, relative)
    raise BuildError(f"Unsupported source transform: {transform}")


def _stash_classical_domain_rule(rule: SourceRule) -> str:
    """Serialize a canonical domain matcher for Stash classical providers."""
    rule_types = {
        Matcher.DOMAIN_SUFFIX: "DOMAIN-SUFFIX",
        Matcher.DOMAIN: "DOMAIN",
        Matcher.DOMAIN_REGEX: "DOMAIN-REGEX",
    }
    try:
        rule_type = rule_types[rule.matcher]
    except KeyError as exc:
        raise BuildError(
            f"Unsupported Stash domain matcher at {rule.location}: {rule.matcher.value}"
        ) from exc
    return f"{rule_type},{rule.value}"


def _stash_classical_ip_rule(rule: SourceRule) -> str:
    """Serialize an IPv4/IPv6 CIDR for Stash classical providers."""
    rule_type = "IP-CIDR" if ":" not in rule.as_cidr() else "IP-CIDR6"
    return f"{rule_type},{rule.as_cidr()}"


def _validate_policy_name(value: Any, source: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 128
        or "/" in value
        or "\\" in value
        or any(ord(char) < 32 or char in ",\r\n" for char in value)
    ):
        raise BuildError(f"Invalid policy/outbound name in {source}: {value!r}")
    return value


def _stash_policy(value: str, transform: str) -> str:
    policies = {
        "direct": "DIRECT",
        "reject": "REJECT",
        "proxy": "PROXY",
    }
    try:
        return policies[value]
    except KeyError as exc:
        raise BuildError(f"Unsupported Stash policy transform: {transform}") from exc


def _stash_domain_route_rule(rule: SourceRule, policy: str) -> str:
    rule_types = {
        Matcher.DOMAIN_SUFFIX: "DOMAIN-SUFFIX",
        Matcher.DOMAIN: "DOMAIN",
        Matcher.DOMAIN_REGEX: "DOMAIN-REGEX",
    }
    try:
        rule_type = rule_types[rule.matcher]
    except KeyError as exc:
        raise BuildError(
            f"Unsupported Stash domain matcher at {rule.location}: {rule.matcher.value}"
        ) from exc
    return f"{rule_type},{rule.value},{policy}"


def _stash_ip_route_rule(rule: SourceRule, policy: str) -> str:
    rule_type = "IP-CIDR" if ":" not in rule.as_cidr() else "IP-CIDR6"
    return f"{rule_type},{rule.as_cidr()},{policy}"


def _mihomo_domain_rule_entry(rule: SourceRule) -> str:
    rule_types = {
        Matcher.DOMAIN_SUFFIX: "DOMAIN-SUFFIX",
        Matcher.DOMAIN: "DOMAIN",
        Matcher.DOMAIN_REGEX: "DOMAIN-REGEX",
    }
    try:
        rule_type = rule_types[rule.matcher]
    except KeyError as exc:
        raise BuildError(
            f"Unsupported Mihomo domain matcher at {rule.location}: {rule.matcher.value}"
        ) from exc
    return f"{rule_type},{rule.value}"


def _mihomo_ip_rule_entry(rule: SourceRule) -> str:
    rule_type = "IP-CIDR" if ":" not in rule.as_cidr() else "IP-CIDR6"
    return f"{rule_type},{rule.as_cidr()}"


def _mihomo_domain_rule(rule: SourceRule, policy: str) -> str:
    rule_types = {
        Matcher.DOMAIN_SUFFIX: "DOMAIN-SUFFIX",
        Matcher.DOMAIN: "DOMAIN",
        Matcher.DOMAIN_REGEX: "DOMAIN-REGEX",
    }
    try:
        rule_type = rule_types[rule.matcher]
    except KeyError as exc:
        raise BuildError(
            f"Unsupported Mihomo domain matcher at {rule.location}: {rule.matcher.value}"
        ) from exc
    return f"{rule_type},{rule.value},{policy}"


def _mihomo_rule(entry: str, policy: str, source: str) -> str:
    """Compatibility wrapper for callers/tests that provide a single source line."""
    return _mihomo_domain_rule(parse_domain_line(entry, source), policy)


def _mihomo_ip_rule_record(rule: SourceRule, policy: str) -> str:
    rule_type = "IP-CIDR" if ":" not in rule.as_cidr() else "IP-CIDR6"
    return f"{rule_type},{rule.as_cidr()},{policy}"


def _mihomo_ip_rule(entry: str, policy: str, source: str) -> str:
    """Compatibility wrapper for callers/tests that provide a single CIDR."""
    return _mihomo_ip_rule_record(parse_ip_line(entry, source), policy)


def _validate_outbound_name(outbound: str, source: str) -> str:
    # sing-box tags are opaque strings. Remnawave's default tag "→ Remnawave"
    # contains both a space and non-ASCII characters, so an ASCII token regex
    # would reject a legitimate dynamically injected outbound.
    try:
        return _validate_policy_name(outbound, f"sing-box source transform {source}")
    except BuildError as exc:
        raise BuildError(
            f"Invalid outbound name in source transform {source}: {outbound!r}"
        ) from exc


def _singbox_headless_domain_rule(rules: list[SourceRule]) -> dict[str, list[str]]:
    """Serialize source matchers without attaching a route action or outbound."""
    fields: dict[str, list[str]] = {
        "domain_suffix": [],
        "domain": [],
        "domain_regex": [],
    }
    field_by_matcher = {
        Matcher.DOMAIN_SUFFIX: "domain_suffix",
        Matcher.DOMAIN: "domain",
        Matcher.DOMAIN_REGEX: "domain_regex",
    }
    for rule in rules:
        field = field_by_matcher.get(rule.matcher)
        if field is None:
            raise BuildError(
                f"Unsupported sing-box domain matcher at {rule.location}: "
                f"{rule.matcher.value}"
            )
        fields[field].append(rule.value)
    return {key: values for key, values in fields.items() if values}


def _singbox_headless_ip_rule(rules: list[SourceRule]) -> dict[str, list[str]]:
    return {"ip_cidr": [rule.as_cidr() for rule in rules]} if rules else {}


def _singbox_domain_records(
    rules: list[SourceRule], outbound: str, source: str
) -> list[dict[str, Any]]:
    outbound = _validate_outbound_name(outbound, source)
    fields: dict[str, list[str]] = {
        "domain_suffix": [],
        "domain": [],
        "domain_regex": [],
    }
    field_by_matcher = {
        Matcher.DOMAIN_SUFFIX: "domain_suffix",
        Matcher.DOMAIN: "domain",
        Matcher.DOMAIN_REGEX: "domain_regex",
    }
    for rule in rules:
        field = field_by_matcher.get(rule.matcher)
        if field is None:
            raise BuildError(
                f"Unsupported sing-box domain matcher at {rule.location}: "
                f"{rule.matcher.value}"
            )
        fields[field].append(rule.value)
    if outbound.lower() == "block":
        return [
            {key: values, "action": "reject"}
            for key, values in fields.items()
            if values
        ]
    return [
        {key: values, "action": "route", "outbound": outbound}
        for key, values in fields.items()
        if values
    ]


def _singbox_domain_rules(
    entries: list[str], outbound: str, source: str
) -> list[dict[str, Any]]:
    """Compatibility wrapper retaining the original helper's public test surface."""
    rules = [parse_domain_line(entry, source, index) for index, entry in enumerate(entries, 1)]
    return _singbox_domain_records(rules, outbound, source)


def _singbox_ip_records(
    rules: list[SourceRule], outbound: str, source: str
) -> list[dict[str, Any]]:
    outbound = _validate_outbound_name(outbound, source)
    networks = [rule.as_cidr() for rule in rules]
    if not networks:
        return []
    if outbound.lower() == "block":
        return [{"ip_cidr": networks, "action": "reject"}]
    return [{"ip_cidr": networks, "action": "route", "outbound": outbound}]


def _singbox_ip_rules(
    entries: list[str], outbound: str, source: str
) -> list[dict[str, Any]]:
    """Compatibility wrapper retaining the original helper's public test surface."""
    rules = [parse_ip_line(entry, source, index) for index, entry in enumerate(entries, 1)]
    return _singbox_ip_records(rules, outbound, source)


def _expand_includes(
    value: Any,
    repo_root: Path,
    variables: dict[str, Any],
    *,
    in_array: bool = False,
) -> Any:
    if isinstance(value, dict):
        return {
            key: _expand_includes(item, repo_root, variables, in_array=False)
            for key, item in value.items()
        }
    if isinstance(value, list):
        expanded: list[Any] = []
        for item in value:
            if isinstance(item, str):
                match = _INCLUDE.fullmatch(item)
                if match:
                    expanded.extend(_read_include(repo_root, match.group(1), match.group(2), match.group(3), variables))
                    continue
            expanded.append(_expand_includes(item, repo_root, variables, in_array=True))
        return expanded
    if isinstance(value, str):
        match = _INCLUDE.fullmatch(value)
        if match:
            if not in_array:
                raise BuildError(
                    "Source includes must be complete string items inside arrays"
                )
            return _read_include(repo_root, match.group(1), match.group(2), match.group(3), variables)
        if value.startswith("@include:"):
            raise BuildError(f"Malformed source include marker: {value!r}")
    return value

def _expand_variables(value: Any, variables: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        return {key: _expand_variables(item, variables) for key, item in value.items()}
    if isinstance(value, list):
        return [_expand_variables(item, variables) for item in value]
    if isinstance(value, str):
        match = _VARIABLE.fullmatch(value)
        if match:
            name = match.group(1)
            if name not in variables:
                raise BuildError(f"Unresolved variable: {name}")
            return variables[name]
        if "${" in value:
            raise BuildError(
                "Variables must occupy a complete string value; "
                f"unsafe interpolation in {value!r}"
            )
    return value


def build_template(
    repo_root: Path,
    manifest: TemplateManifest,
    supplied_variables: dict[str, Any] | None = None,
) -> Any:
    template_path = _safe_repo_path(repo_root, manifest.template)
    try:
        raw_template = template_path.read_text(encoding="utf-8")
        if manifest.output_type == "yaml":
            # PyYAML drops comments. Promote Remnawave's documented empty
            # insertion-point comments to an explicit scalar so that the
            # serializer can restore the exact marker after rendering.
            raw_template = _REMNAWAVE_INSERTION_MARKER.sub(
                lambda match: f"{match.group('key')}{_REMNAWAVE_INSERTION_SENTINEL}",
                raw_template,
            )
            document = yaml.safe_load(raw_template)
        else:
            document = json.loads(raw_template)
    except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        raise BuildError(f"Template {manifest.id}: invalid {manifest.output_type.upper()} template: {exc}") from exc

    variables = resolve_variables(manifest, supplied_variables or {})
    document = _expand_includes(document, repo_root, variables)
    document = _expand_variables(document, variables)
    validate_output(document, manifest)
    return document


def serialize_document(document: Any, output_type: str) -> str:
    if output_type == "yaml":
        rendered = yaml.safe_dump(document, allow_unicode=True, sort_keys=False)
        return rendered.replace(
            f": {_REMNAWAVE_INSERTION_SENTINEL}",
            ": # LEAVE THIS LINE!",
        )
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def validate_output(document: Any, manifest: TemplateManifest) -> None:
    if not isinstance(document, (dict, list)):
        raise ValidationError(
            f"{manifest.target} {manifest.output_type.upper()} output must be an object or array"
        )

    serialized = json.dumps(document, ensure_ascii=False)
    if "@include:" in serialized:
        raise ValidationError("Unexpanded @include marker remains in output")
    if "__BALANCER_TAG__" in serialized or "${" in serialized:
        raise ValidationError("Unresolved placeholder remains in output")

    for required in manifest.required_paths:
        current = document
        try:
            for part in required.split("."):
                current = current[int(part)] if isinstance(current, list) else current[part]
        except (KeyError, IndexError, TypeError, ValueError):
            raise ValidationError(f"Required output path is missing: {required}") from None

    tags = _collect_tags(document)
    missing = sorted(set(manifest.required_tags) - tags)
    if missing:
        raise ValidationError(f"Required tag(s) missing from generated output: {', '.join(missing)}")


def _collect_tags(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key in ("tag", "outboundTag", "balancerTag", "inboundTag"):
            candidate = value.get(key)
            if isinstance(candidate, str):
                found.add(candidate)
            elif isinstance(candidate, list):
                found.update(item for item in candidate if isinstance(item, str))
        for child in value.values():
            found.update(_collect_tags(child))
    elif isinstance(value, list):
        for child in value:
            found.update(_collect_tags(child))
    return found
