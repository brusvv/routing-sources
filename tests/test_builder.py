import json
from pathlib import Path

import pytest
import yaml

from routing_sources.builder import build_template, serialize_document
from routing_sources.errors import BuildError
from routing_sources.manifest import (
    discover_manifests,
    load_manifest,
)


ROOT = Path(__file__).resolve().parents[1]


def get_manifest(template_id: str):
    return next(
        item for _, item in discover_manifests(ROOT / "templates") if item.id == template_id
    )


def test_catalog_discovers_three_xray_templates():
    items = discover_manifests(ROOT / "templates")
    assert {item.id for _, item in items} >= {
        "xray-foreign-single",
        "xray-foreign-single-settings",
        "xray-foreign-single-dns",
    }


def test_xray_routing_template_expands_sources_and_variables():
    result = build_template(ROOT, get_manifest("xray-foreign-single"), {"balancer_tag": "proxy"})
    serialized = json.dumps(result)
    assert "@include:" not in serialized
    assert "__BALANCER_TAG__" not in serialized
    assert "${" not in serialized
    assert result[3]["domain"]
    assert result[3]["domain"][0].startswith("domain:")
    assert result[5]["domain"][0].startswith("regexp:")
    assert result[8]["ip"][0] == "10.0.0.0/8"
    assert result[1]["balancerTag"] == "proxy"
    assert result[-1]["balancerTag"] == "proxy"


def test_missing_required_variable_fails():
    with pytest.raises(BuildError, match="Missing required variable"):
        build_template(ROOT, get_manifest("xray-foreign-single"))


def test_unknown_variable_fails():
    with pytest.raises(BuildError, match="Unknown template variable"):
        build_template(ROOT, get_manifest("xray-foreign-single"), {"balancer_tag": "proxy", "typo": 1})


def test_wrong_variable_type_fails():
    with pytest.raises(BuildError, match="must have type"):
        build_template(ROOT, get_manifest("xray-foreign-single"), {"balancer_tag": 1})


def test_include_path_traversal_is_rejected(tmp_path: Path):
    template_root = tmp_path / "templates" / "xray"
    template_root.mkdir(parents=True)
    (tmp_path / "outside.txt").write_text("bad.example", encoding="utf-8")
    (template_root / "t.json").write_text('["@include:../outside.txt"]', encoding="utf-8")
    (template_root / "manifest.json").write_text(json.dumps({
        "id": "safe-test",
        "version": 1,
        "name": "Safe",
        "target": "xray",
        "template": "templates/xray/t.json",
        "output": "dist/test.json",
        "variables": []
    }), encoding="utf-8")
    manifest = load_manifest(template_root / "manifest.json")
    with pytest.raises(BuildError, match="escapes repository root"):
        build_template(tmp_path, manifest)


def test_settings_and_dns_templates_build():
    settings = build_template(ROOT, get_manifest("xray-foreign-single-settings"))
    dns = build_template(ROOT, get_manifest("xray-foreign-single-dns"))
    assert settings["domainStrategy"] == "IPIfNonMatch"
    assert len(dns["servers"]) == 3
    assert dns["servers"][0]["domains"]


def test_include_marker_is_rejected_outside_array(tmp_path: Path):
    template_root = tmp_path / "templates" / "xray"
    template_root.mkdir(parents=True)
    (tmp_path / "source.txt").write_text("bad.example", encoding="utf-8")
    (template_root / "t.json").write_text(
        json.dumps({"domain": "@include:source.txt"}), encoding="utf-8"
    )
    manifest_path = template_root / "manifest.json"
    manifest_path.write_text(json.dumps({
        "id": "include-object-test",
        "version": 1,
        "name": "Include Object Test",
        "target": "xray",
        "template": "templates/xray/t.json",
        "output": "dist/t.json",
        "variables": []
    }), encoding="utf-8")
    manifest = load_manifest(manifest_path)
    with pytest.raises(BuildError, match="inside arrays"):
        build_template(tmp_path, manifest)


def test_partial_variable_interpolation_is_rejected(tmp_path: Path):
    template_root = tmp_path / "templates" / "xray"
    template_root.mkdir(parents=True)
    (template_root / "t.json").write_text(
        json.dumps({"tag": "prefix-${tag}"}), encoding="utf-8"
    )
    manifest_path = template_root / "manifest.json"
    manifest_path.write_text(json.dumps({
        "id": "partial-var-test",
        "version": 1,
        "name": "Partial Variable Test",
        "target": "xray",
        "template": "templates/xray/t.json",
        "output": "dist/t.json",
        "variables": [{"name": "tag", "type": "string"}]
    }), encoding="utf-8")
    manifest = load_manifest(manifest_path)
    with pytest.raises(BuildError, match="complete string value"):
        build_template(tmp_path, manifest, {"tag": "safe"})


def test_cli_accepts_typed_variable_values():
    from routing_sources.cli import _parse_variables, make_parser

    parser = make_parser()
    args = parser.parse_args([
        "build", "example", "--var", "enabled=true", "--var", "count=3",
        "--var", "label=foreign"
    ])
    values = _parse_variables(args)
    assert values == {"enabled": True, "count": 3, "label": "foreign"}

def test_source_list_rejects_nested_placeholders(tmp_path: Path):
    template_root = tmp_path / "templates" / "xray"
    template_root.mkdir(parents=True)
    (tmp_path / "sources.txt").write_text(
        "ok.example\n@include:other.txt\n", encoding="utf-8"
    )
    (template_root / "t.json").write_text(
        json.dumps(["@include:sources.txt"]), encoding="utf-8"
    )
    manifest_path = template_root / "manifest.json"
    manifest_path.write_text(json.dumps({
        "id": "nested-include-test",
        "version": 1,
        "name": "Nested Include Test",
        "target": "xray",
        "template": "templates/xray/t.json",
        "output": "dist/t.json",
        "variables": []
    }), encoding="utf-8")
    manifest = load_manifest(manifest_path)
    with pytest.raises(BuildError, match="Nested include markers"):
        build_template(tmp_path, manifest)

def test_mihomo_yaml_template_builds_native_yaml():
    manifest = get_manifest("mihomo-foreign-single")
    result = build_template(ROOT, manifest, {"proxy_name": "MY_EXISTING_PROXY"})
    assert result["mode"] == "rule"
    assert result["rules"][-1] == "MATCH,PROXY"
    assert result["proxy-groups"][0]["proxies"] == ["MY_EXISTING_PROXY"]
    assert "RULE-SET,ads,REJECT" in result["rules"]
    assert "RULE-SET,proxy-selected,PROXY" in result["rules"]
    assert not any(rule.startswith("DOMAIN-REGEX,") for rule in result["rules"])
    assert result["rule-providers"]["ads"] == {
        "type": "file",
        "behavior": "classical",
        "format": "yaml",
        "path": "./rules/ads.yaml",
    }


def test_mihomo_ipv6_cidr_transform_is_native():
    from routing_sources.builder import _mihomo_ip_rule

    assert _mihomo_ip_rule("fc00::/7", "DIRECT", "fixture") == "IP-CIDR6,fc00::/7,DIRECT"

def test_sing_box_route_template_uses_native_actions():
    manifest = get_manifest("sing-box-foreign-single")
    result = build_template(ROOT, manifest, {"proxy_name": "proxy"})
    rules = result["route"]["rules"]
    assert result["route"]["final"] == "proxy"
    assert [item["tag"] for item in result["route"]["rule_set"]] == [
        "ads", "bittorrent-trackers", "proxy-selected", "direct-local", "private-reserved"
    ]
    assert rules[1] == {"rule_set": ["ads"], "action": "reject"}
    assert rules[3] == {"rule_set": ["proxy-selected"], "action": "route", "outbound": "proxy"}
    assert all("rule_set" in rule for rule in rules[1:])


def test_sing_box_rejects_invalid_outbound_names():
    from routing_sources.builder import _singbox_domain_rules

    with pytest.raises(BuildError, match="Invalid outbound name"):
        _singbox_domain_rules(["domain:example.org"], "../escape", "fixture")


def test_mihomo_provider_payloads_are_classical_rules():
    ads = build_template(ROOT, get_manifest("mihomo-provider-ads"))
    private = build_template(ROOT, get_manifest("mihomo-provider-private-reserved"))

    assert ads["payload"]
    assert all(rule.count(",") == 1 for rule in ads["payload"])
    assert ads["payload"][0].startswith("DOMAIN-SUFFIX,")
    assert private["payload"][0] == "IP-CIDR,10.0.0.0/8"
    assert any(rule.startswith("IP-CIDR6,") for rule in private["payload"])


def test_sing_box_source_rule_sets_are_actionless_headless_rules():
    ads = build_template(ROOT, get_manifest("sing-box-ruleset-ads"))
    trackers = build_template(ROOT, get_manifest("sing-box-ruleset-bittorrent-trackers"))
    private = build_template(ROOT, get_manifest("sing-box-ruleset-private-reserved"))

    assert ads["version"] == 1
    assert "domain_suffix" in ads["rules"][0]
    assert "action" not in ads["rules"][0]
    assert {"domain", "domain_regex"} <= set(trackers["rules"][0])
    assert "ip_cidr" in private["rules"][0]
    assert "action" not in private["rules"][0]



def test_stash_yaml_template_uses_stash_local_provider_contract():
    result = build_template(ROOT, get_manifest("stash-foreign-single"), {
        "proxy_name": "MY_STASH_OUTBOUND"
    })

    assert result["proxy-groups"][0]["proxies"] == ["MY_STASH_OUTBOUND"]
    assert result["rules"][-1] == "MATCH,PROXY"
    assert result["rule-providers"]["ads"] == {
        "behavior": "classical",
        "format": "yaml",
        "path": "./rules/ads.yaml",
    }
    assert "type" not in result["rule-providers"]["ads"]


def test_stash_provider_payload_supports_regex_and_ipv6():
    trackers = build_template(ROOT, get_manifest("stash-provider-bittorrent-trackers"))
    private = build_template(ROOT, get_manifest("stash-provider-private-reserved"))

    assert any(rule.startswith("DOMAIN-REGEX,") for rule in trackers["payload"])
    assert any(rule.startswith("IP-CIDR6,") for rule in private["payload"])
    assert all(rule.count(",") == 1 for rule in trackers["payload"])



def test_tracker_regex_source_uses_single_regex_escapes():
    from routing_sources.rules import parse_domain_source

    source = (ROOT / "sources" / "domains" / "bittorrent-trackers-new.txt").read_text(
        encoding="utf-8"
    )
    rules = parse_domain_source(source, "bittorrent-trackers-new.txt")
    values = [rule.value for rule in rules if rule.matcher.value == "domain_regex"]

    assert values == [
        r"^bt[0-9]*\.t-ru\.org$",
        r"^bt[0-9]*\.nnm-club\.[a-z]+$",
    ]



def test_remnawave_yaml_markers_survive_yaml_rendering():
    manifest = get_manifest("mihomo-remnawave-foreign-single")
    document = build_template(ROOT, manifest)
    assert document["proxies"] == "__ROUTING_SOURCES_REMNAWAVE_INSERTION_POINT__"
    assert (
        document["proxy-groups"][0]["proxies"]
        == "__ROUTING_SOURCES_REMNAWAVE_INSERTION_POINT__"
    )

    rendered = serialize_document(document, "yaml")
    assert rendered.count("proxies: # LEAVE THIS LINE!") == 2
    assert "__ROUTING_SOURCES_REMNAWAVE_INSERTION_POINT__" not in rendered
    reparsed = yaml.safe_load(rendered)
    assert reparsed["proxies"] is None
    assert reparsed["proxy-groups"][0]["proxies"] is None


def test_remnawave_sing_box_profile_uses_unicode_selector_tag():
    manifest = get_manifest("sing-box-remnawave-foreign-single")
    result = build_template(ROOT, manifest)
    assert result["route"]["final"] == "→ Remnawave"
    selector = next(
        item for item in result["outbounds"] if item.get("type") == "selector"
    )
    assert selector["tag"] == "→ Remnawave"
    proxy_rules = [
        rule for rule in result["route"]["rules"]
        if rule.get("outbound") == "→ Remnawave"
    ]
    assert proxy_rules
    assert all(rule["action"] == "route" for rule in proxy_rules)


def test_remnawave_xray_template_uses_virtual_host_as_proxy_outbound():
    manifest = get_manifest("xray-remnawave-foreign-single")
    result = build_template(ROOT, manifest)
    assert result["remnawave"] == {"addVirtualHostAsOutbound": True}
    assert [item["tag"] for item in result["outbounds"]] == ["direct", "block"]
    assert any(
        rule.get("outboundTag") == "proxy"
        for rule in result["routing"]["rules"]
    )
    assert any(
        rule.get("domain", [None])[0].startswith("regexp:")
        for rule in result["routing"]["rules"]
        if "domain" in rule
    )


def test_remnawave_stash_profile_uses_panel_injected_proxy_group():
    manifest = get_manifest("stash-remnawave-foreign-single")
    result = build_template(ROOT, manifest, {"proxy_group": "→ Remnawave"})
    proxy_rules = [
        rule for rule in result["rules"]
        if rule.endswith(",→ Remnawave")
    ]
    assert proxy_rules
    assert result["proxy-groups"][0]["name"] == "→ Remnawave"
    assert result["proxy-groups"][0]["proxies"] == (
        "__ROUTING_SOURCES_REMNAWAVE_INSERTION_POINT__"
    )
