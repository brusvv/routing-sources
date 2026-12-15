"""Behavioral contract tests over generated native routing artifacts.

These tests do not emulate the native cores in full. They evaluate the exact
compiled rule/provider structures for a small, explicit set of domain and IP
fixtures, asserting first-match precedence and cross-target policy parity.
"""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

from routing_sources.manifest import discover_manifests
from routing_sources.profiles import build_profile, discover_profiles


ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {
    manifest.id: manifest
    for _, manifest in discover_manifests(ROOT / "templates")
}
PROFILES = {
    profile.id: profile
    for _, profile in discover_profiles(ROOT / "profiles", MANIFESTS)
}
TARGETS = {
    "xray": ("xray-foreign-single", {"balancer_tag": "PROXY"}),
    "mihomo": ("mihomo-foreign-single", {"proxy_name": "EXISTING_PROXY"}),
    "mihomo-inline": (
        "mihomo-foreign-single-inline", {"proxy_name": "EXISTING_PROXY"}
    ),
    "sing-box": ("sing-box-foreign-single", {"proxy_name": "EXISTING_PROXY"}),
    "sing-box-inline": (
        "sing-box-foreign-single-inline", {"proxy_name": "EXISTING_PROXY"}
    ),
    "stash": ("stash-foreign-single", {"proxy_name": "EXISTING_PROXY"}),
    "stash-inline": (
        "stash-foreign-single-inline", {"proxy_name": "EXISTING_PROXY"}
    ),
}


@dataclass(frozen=True)
class Decision:
    action: str
    rule: str


def _build_bundle(profile_id: str, variables: dict[str, str]) -> dict[str, object]:
    profile = PROFILES[profile_id]
    artifacts = build_profile(profile, MANIFESTS, ROOT, variables)
    parsed: dict[str, object] = {}
    for artifact in artifacts:
        suffix = Path(artifact.path).suffix.lower()
        if suffix in {".yaml", ".yml"}:
            parsed[artifact.path] = yaml.safe_load(artifact.content)
        elif suffix == ".json":
            parsed[artifact.path] = json.loads(artifact.content)
        else:
            raise AssertionError(f"Unexpected artifact format: {artifact.path}")
    return parsed


@pytest.fixture(scope="module")
def bundles() -> dict[str, dict[str, object]]:
    return {
        target: _build_bundle(profile_id, variables)
        for target, (profile_id, variables) in TARGETS.items()
    }


def _domain_suffix_match(domain: str, suffix: str) -> bool:
    domain = domain.rstrip(".").lower()
    suffix = suffix.rstrip(".").lower()
    return domain == suffix or domain.endswith("." + suffix)


def _domain_matcher_match(matcher: str, value: str, domain: str) -> bool:
    if matcher in {"domain", "DOMAIN-SUFFIX"}:
        return _domain_suffix_match(domain, value)
    if matcher in {"full", "DOMAIN"}:
        return domain.rstrip(".").lower() == value.rstrip(".").lower()
    if matcher in {"regexp", "DOMAIN-REGEX"}:
        return re.search(value, domain, flags=re.IGNORECASE) is not None
    raise AssertionError(f"Unsupported domain matcher in test fixture: {matcher}")


def _xray_domain_match(entry: str, domain: str) -> bool:
    matcher, separator, value = entry.partition(":")
    if not separator:
        raise AssertionError(f"Invalid Xray source matcher: {entry}")
    return _domain_matcher_match(matcher, value, domain)


def _ip_match(cidr: str, address: str) -> bool:
    return ipaddress.ip_address(address) in ipaddress.ip_network(cidr, strict=False)


def _xray_port_match(expression: str, port: int) -> bool:
    for item in expression.split(","):
        if "-" in item:
            start, end = item.split("-", 1)
            if int(start) <= port <= int(end):
                return True
        elif int(item) == port:
            return True
    return False


def _evaluate_xray(
    bundle: dict[str, object],
    *,
    domain: str | None = None,
    address: str | None = None,
    network: str = "tcp",
    port: int = 443,
    protocol: str | None = None,
) -> Decision:
    rules = bundle["routing/rules.json"]
    assert isinstance(rules, list)
    labels = {
        3: "ads",
        4: "bittorrent-protocol",
        5: "bittorrent-trackers",
        6: "proxy-selected",
        7: "direct-local",
        8: "private-reserved",
        9: "udp-443",
        10: "default",
    }
    for index, rule in enumerate(rules):
        # The test traffic is not tagged as one of the DNS inbounds. Rules
        # constrained only by inboundTag therefore cannot match this fixture.
        if not any(
            key in rule for key in ("domain", "ip", "protocol", "network", "port")
        ):
            continue
        if "domain" in rule and (
            domain is None
            or not any(_xray_domain_match(item, domain) for item in rule["domain"])
        ):
            continue
        if "ip" in rule and (
            address is None
            or not any(_ip_match(item, address) for item in rule["ip"])
        ):
            continue
        if "protocol" in rule and (
            protocol is None or protocol not in rule["protocol"]
        ):
            continue
        if "network" in rule and network not in rule["network"].split(","):
            continue
        if "port" in rule and not _xray_port_match(str(rule["port"]), port):
            continue

        if "outboundTag" in rule:
            outbound = rule["outboundTag"]
            action = "reject" if outbound == "block" else "direct"
            return Decision(action, labels.get(index, f"xray-rule-{index}"))
        if "balancerTag" in rule:
            return Decision("proxy", labels.get(index, f"xray-rule-{index}"))

    # The profile's final network rule/balancer handles all remaining traffic.
    return Decision("proxy", "default")


def _classical_rule_match(rule: str, *, domain: str | None, address: str | None) -> bool:
    parts = rule.split(",", 1)
    if len(parts) != 2:
        raise AssertionError(f"Invalid classical provider rule: {rule}")
    matcher, value = parts
    if matcher in {"DOMAIN-SUFFIX", "DOMAIN", "DOMAIN-REGEX"}:
        return domain is not None and _domain_matcher_match(matcher, value, domain)
    if matcher in {"IP-CIDR", "IP-CIDR6"}:
        return address is not None and _ip_match(value, address)
    raise AssertionError(f"Unsupported classical matcher in test fixture: {matcher}")


def _policy_decision(policy: str, rule: str) -> Decision:
    normalized = policy.upper()
    if normalized in {"REJECT", "BLOCK"}:
        return Decision("reject", rule)
    if normalized == "DIRECT":
        return Decision("direct", rule)
    return Decision("proxy", rule)


def _evaluate_clash_family(
    bundle: dict[str, object],
    *,
    domain: str | None = None,
    address: str | None = None,
) -> Decision:
    config = bundle["config.yaml"]
    assert isinstance(config, dict)
    providers = {
        path.removeprefix("rules/").removesuffix(".yaml"): payload["payload"]
        for path, payload in bundle.items()
        if path.startswith("rules/") and path.endswith(".yaml")
    }
    for name, provider in config.get("rule-providers", {}).items():
        if provider.get("type") == "inline":
            providers[name] = provider["payload"]
    for line in config["rules"]:
        parts = line.split(",", 2)
        matcher = parts[0]
        if matcher == "MATCH":
            return _policy_decision(parts[1], "default")
        if matcher == "RULE-SET":
            name, policy = parts[1], parts[2]
            if name not in providers:
                raise AssertionError(f"Missing generated provider: {name}")
            if any(
                _classical_rule_match(rule, domain=domain, address=address)
                for rule in providers[name]
            ):
                return _policy_decision(policy, name)
            continue
        if len(parts) != 3:
            raise AssertionError(f"Invalid generated route rule: {line}")
        _, value, policy = parts
        if _classical_rule_match(
            f"{matcher},{value}", domain=domain, address=address
        ):
            return _policy_decision(policy, matcher.lower())

    raise AssertionError("Mihomo/Stash fixture has no terminal MATCH rule")


def _headless_rule_match(
    rule: dict[str, object],
    *,
    domain: str | None,
    address: str | None,
) -> bool:
    for value in rule.get("domain_suffix", []):
        if domain is not None and _domain_suffix_match(domain, value):
            return True
    for value in rule.get("domain", []):
        if domain is not None and domain.rstrip(".").lower() == value.lower():
            return True
    for value in rule.get("domain_regex", []):
        if domain is not None and re.search(value, domain, re.IGNORECASE):
            return True
    for value in rule.get("ip_cidr", []):
        if address is not None and _ip_match(value, address):
            return True
    return False


def _evaluate_sing_box(
    bundle: dict[str, object],
    *,
    domain: str | None = None,
    address: str | None = None,
) -> Decision:
    config = bundle["config.json"]
    assert isinstance(config, dict)
    route = config["route"]
    rule_sets = {
        Path(path).stem: payload["rules"]
        for path, payload in bundle.items()
        if path.startswith("rules/") and path.endswith(".json")
    }
    for index, rule in enumerate(route["rules"]):
        matched = False
        if domain is not None:
            matched = any(
                _domain_suffix_match(domain, value)
                for value in rule.get("domain_suffix", [])
            ) or any(
                domain.rstrip(".").lower() == value.lower()
                for value in rule.get("domain", [])
            ) or any(
                re.search(value, domain, re.IGNORECASE)
                for value in rule.get("domain_regex", [])
            )
        if address is not None:
            matched = matched or any(
                _ip_match(value, address) for value in rule.get("ip_cidr", [])
            )
        if matched and "action" in rule:
            if rule["action"] == "reject":
                return Decision("reject", f"inline-rule-{index}")
            outbound = rule.get("outbound", "direct")
            return Decision(
                "direct" if outbound == "direct" else "proxy",
                f"inline-rule-{index}",
            )
        if "rule_set" in rule:
            matched_tag = None
            for tag in rule["rule_set"]:
                if tag not in rule_sets:
                    raise AssertionError(f"Missing generated sing-box rule-set: {tag}")
                if any(
                    _headless_rule_match(item, domain=domain, address=address)
                    for item in rule_sets[tag]
                ):
                    matched_tag = tag
                    break
            if matched_tag is None:
                continue
            action = rule["action"]
            if action == "reject":
                return Decision("reject", matched_tag)
            outbound = rule.get("outbound", "direct")
            return Decision(
                "direct" if outbound == "direct" else "proxy",
                matched_tag,
            )

    return Decision(
        "direct" if route["final"] == "direct" else "proxy",
        "default",
    )


def _evaluate(target: str, bundle: dict[str, object], **query) -> Decision:
    if target == "xray":
        return _evaluate_xray(bundle, **query)
    if target in {"mihomo", "mihomo-inline", "stash", "stash-inline"}:
        return _evaluate_clash_family(bundle, **query)
    if target in {"sing-box", "sing-box-inline"}:
        return _evaluate_sing_box(bundle, **query)
    raise AssertionError(f"Unknown test target: {target}")


CASES = [
    pytest.param(
        "mc.yandex.ru", None, "reject", "ads",
        id="ads-beats-broad-direct-local",
    ),
    pytest.param(
        "cdn.mc.yandex.ru", None, "reject", "ads",
        id="domain-suffix-matches-subdomain",
    ),
    pytest.param(
        "bt4.t-ru.org", None, "direct", "bittorrent-trackers",
        id="tracker-regex-t-ru",
    ),
    pytest.param(
        "bt4.nnm-club.to", None, "direct", "bittorrent-trackers",
        id="tracker-regex-nnm-club",
    ),
    pytest.param(
        "bt4Xt-ru.org", None, "proxy", "default",
        id="tracker-regex-requires-literal-dot",
    ),
    pytest.param(
        "tracker.opentrackr.org", None, "direct", "bittorrent-trackers",
        id="tracker-exact-match",
    ),
    pytest.param(
        "sub.tracker.opentrackr.org", None, "proxy", "default",
        id="exact-tracker-does-not-match-arbitrary-subdomain",
    ),
    pytest.param(
        "sub.rutracker.ru", None, "proxy", "proxy-selected",
        id="proxy-selected-beats-broad-direct-local",
    ),
    pytest.param(
        "habr.com", None, "direct", "direct-local",
        id="direct-local-domain",
    ),
    pytest.param(
        "yandex.ru.evil.test", None, "proxy", "default",
        id="domain-suffix-does-not-match-lookalike",
    ),
    pytest.param(
        None, "192.168.10.5", "direct", "private-reserved",
        id="private-ipv4",
    ),
    pytest.param(
        None, "fc00::42", "direct", "private-reserved",
        id="private-ipv6",
    ),
    pytest.param(
        None, "8.8.8.8", "proxy", "default",
        id="public-ip-falls-through-to-proxy",
    ),
]


@pytest.mark.parametrize("domain,address,expected_action,expected_rule", CASES)
def test_routing_policy_matches_across_all_targets(
    bundles, domain, address, expected_action, expected_rule
):
    for target, bundle in bundles.items():
        decision = _evaluate(target, bundle, domain=domain, address=address)
        assert decision.action == expected_action, (
            target, domain, address, decision
        )
        if target not in {"mihomo-inline", "sing-box-inline", "stash-inline"}:
            assert decision.rule == expected_rule, (
                target, domain, address, decision
            )


def test_xray_retains_target_specific_udp_443_and_bittorrent_protocol_rules(bundles):
    xray = bundles["xray"]

    quic = _evaluate_xray(
        xray, address="8.8.8.8", network="udp", port=443
    )
    assert quic == Decision("reject", "udp-443")

    bittorrent = _evaluate_xray(
        xray, domain="unlisted.example", protocol="bittorrent"
    )
    assert bittorrent == Decision("direct", "bittorrent-protocol")


def test_mihomo_has_no_unscoped_tracker_regex_policy(bundles):
    config = bundles["mihomo"]["config.yaml"]
    assert isinstance(config, dict)
    assert not any(
        line.startswith("DOMAIN-REGEX,")
        for line in config["rules"]
    )



def test_mihomo_inline_and_provider_presets_have_identical_route_decisions(bundles):
    cases = [
        {"domain": "mc.yandex.ru"},
        {"domain": "bt4.t-ru.org"},
        {"domain": "tracker.opentrackr.org"},
        {"domain": "sub.rutracker.org"},
        {"domain": "habr.com"},
        {"domain": "yandex.ru.evil.test"},
        {"address": "192.168.10.5"},
        {"address": "fc00::42"},
        {"address": "8.8.8.8"},
    ]
    for query in cases:
        providers = _evaluate("mihomo", bundles["mihomo"], **query)
        inline = _evaluate("mihomo-inline", bundles["mihomo-inline"], **query)
        assert inline.action == providers.action, (query, providers, inline)



@pytest.mark.parametrize(
    ("target", "inline_target"),
    [
        ("mihomo", "mihomo-inline"),
        ("sing-box", "sing-box-inline"),
        ("stash", "stash-inline"),
    ],
)
def test_sidecar_and_single_document_profiles_have_identical_policy_actions(
    bundles, target, inline_target
):
    queries = [
        {"domain": "mc.yandex.ru"},
        {"domain": "bt4.t-ru.org"},
        {"domain": "tracker.opentrackr.org"},
        {"domain": "sub.rutracker.ru"},
        {"domain": "habr.com"},
        {"domain": "yandex.ru.evil.test"},
        {"address": "192.168.10.5"},
        {"address": "fc00::42"},
        {"address": "8.8.8.8"},
    ]
    for query in queries:
        sidecar = _evaluate(target, bundles[target], **query)
        inline = _evaluate(inline_target, bundles[inline_target], **query)
        assert inline.action == sidecar.action, (
            target, inline_target, query, sidecar, inline
        )
