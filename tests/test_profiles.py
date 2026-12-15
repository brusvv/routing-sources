import json
import re
from pathlib import Path

import pytest
import yaml

from routing_sources.cli import main
from routing_sources.errors import BuildError, ManifestError
from routing_sources.manifest import discover_manifests
from routing_sources.profiles import build_profile, discover_profiles, load_profile


ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {
    manifest.id: manifest
    for _, manifest in discover_manifests(ROOT / "templates")
}


def get_profile(profile_id):
    return next(
        profile
        for _, profile in discover_profiles(ROOT / "profiles", MANIFESTS)
        if profile.id == profile_id
    )


def test_catalog_discovers_one_bundle_for_each_supported_target():
    profiles = discover_profiles(ROOT / "profiles", MANIFESTS)

    assert {profile.target for _, profile in profiles} == {"xray", "mihomo", "sing-box", "stash"}
    assert {profile.id for _, profile in profiles} == {
        "xray-foreign-single",
        "mihomo-foreign-single",
        "mihomo-foreign-single-inline",
        "sing-box-foreign-single",
        "sing-box-foreign-single-inline",
        "stash-foreign-single",
        "stash-foreign-single-inline",
        "mihomo-remnawave-foreign-single",
        "stash-remnawave-foreign-single",
        "sing-box-remnawave-foreign-single",
        "xray-remnawave-foreign-single",
    }


def test_mihomo_bundle_builds_config_and_all_five_rule_providers():
    profile = get_profile("mihomo-foreign-single")
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {"proxy_name": "MY_EXISTING_PROXY"}
    )
    by_path = {artifact.path: artifact.content for artifact in artifacts}

    assert len(artifacts) == 6
    config = yaml.safe_load(by_path["config.yaml"])
    assert config["proxy-groups"][0]["proxies"] == ["MY_EXISTING_PROXY"]
    assert set(config["rule-providers"]) == {
        "ads",
        "bittorrent-trackers",
        "proxy-selected",
        "direct-local",
        "private-reserved",
    }
    assert yaml.safe_load(by_path["rules/ads.yaml"])["payload"]


def test_sing_box_bundle_builds_config_and_all_five_rule_sets():
    profile = get_profile("sing-box-foreign-single")
    artifacts = build_profile(profile, MANIFESTS, ROOT, {"proxy_name": "MY_PROXY"})
    by_path = {artifact.path: artifact.content for artifact in artifacts}

    assert len(artifacts) == 6
    config = json.loads(by_path["config.json"])
    assert config["route"]["final"] == "MY_PROXY"
    proxy_rule = next(
        rule for rule in config["route"]["rules"]
        if rule.get("rule_set") == ["proxy-selected"]
    )
    assert proxy_rule["outbound"] == "MY_PROXY"
    assert len(config["route"]["rule_set"]) == 5
    assert json.loads(by_path["rules/ads.json"])["version"] == 1


def test_xray_bundle_builds_routing_settings_and_dns():
    profile = get_profile("xray-foreign-single")
    artifacts = build_profile(profile, MANIFESTS, ROOT, {"balancer_tag": "foreign"})
    by_path = {artifact.path: artifact.content for artifact in artifacts}

    assert set(by_path) == {
        "routing/rules.json",
        "routing/settings.json",
        "dns/config.json",
    }
    assert json.loads(by_path["routing/rules.json"])[-1]["balancerTag"] == "foreign"


def test_profile_rejects_unknown_variable_before_build():
    profile = get_profile("mihomo-foreign-single")

    with pytest.raises(BuildError, match="Unknown profile variable"):
        build_profile(profile, MANIFESTS, ROOT, {"proxy_name": "proxy", "typo": "bad"})


@pytest.mark.parametrize("unsafe_path", ["../outside.json", "/tmp/outside.json", "C:/outside.json", "."])
def test_profile_rejects_unsafe_artifact_paths(tmp_path: Path, unsafe_path: str):
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(
        json.dumps({
            "id": "unsafe-profile",
            "version": 1,
            "name": "Unsafe",
            "target": "mihomo",
            "delivery_mode": "single-document",
            "artifacts": [{
                "template_id": "mihomo-foreign-single",
                "path": unsafe_path,
                "variables": ["proxy_name"],
            }],
        }),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="unsafe artifact path"):
        load_profile(profile_path, MANIFESTS)



def test_cli_build_profile_writes_complete_bundle(tmp_path: Path):
    output = tmp_path / "mihomo-bundle"
    result = main([
        "--root",
        str(ROOT),
        "build-profile",
        "mihomo-foreign-single",
        "--var",
        "proxy_name=MY_PROXY",
        "-o",
        str(output),
    ])

    assert result == 0
    assert (output / "config.yaml").is_file()
    assert (output / "rules" / "ads.yaml").is_file()
    assert (output / "rules" / "private-reserved.yaml").is_file()


def test_profile_rejects_file_directory_path_collisions(tmp_path: Path):
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(
        json.dumps({
            "id": "collision-profile",
            "version": 1,
            "name": "Collision",
            "target": "mihomo",
            "delivery_mode": "sidecar-bundle",
            "artifacts": [
                {
                    "template_id": "mihomo-foreign-single",
                    "path": "bundle",
                    "variables": ["proxy_name"],
                },
                {
                    "template_id": "mihomo-provider-ads",
                    "path": "bundle/ads.yaml",
                },
            ],
        }),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="conflicting artifact path"):
        load_profile(profile_path, MANIFESTS)


def test_stash_bundle_builds_config_and_all_five_rule_providers():
    profile = get_profile("stash-foreign-single")
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {"proxy_name": "MY_STASH_OUTBOUND"}
    )
    by_path = {artifact.path: artifact.content for artifact in artifacts}

    assert len(artifacts) == 6
    config = yaml.safe_load(by_path["config.yaml"])
    assert config["proxy-groups"][0]["proxies"] == ["MY_STASH_OUTBOUND"]
    assert set(config["rule-providers"]) == {
        "ads",
        "bittorrent-trackers",
        "proxy-selected",
        "direct-local",
        "private-reserved",
    }
    assert "type" not in config["rule-providers"]["ads"]
    trackers = yaml.safe_load(by_path["rules/bittorrent-trackers.yaml"])
    assert any(rule.startswith("DOMAIN-REGEX,") for rule in trackers["payload"])



def test_mihomo_sidecar_profile_is_not_a_subscription_response():
    profile = get_profile("mihomo-foreign-single")

    assert profile.target == "mihomo"
    assert profile.remnawave_response_types == ()
    assert profile.client_agents == ()
    assert profile.delivery_mode == "sidecar-bundle"


def test_profile_accepts_arbitrary_user_defined_client_agent_names(tmp_path: Path):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single.json").read_text(
            encoding="utf-8"
        )
    )
    original["client_agents"] = [
        "My custom Android client",
        "Desktop Agent / nightly",
    ]
    profile_path = tmp_path / "custom-mihomo-profile.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    profile = load_profile(profile_path, MANIFESTS)

    assert profile.target == "mihomo"
    assert profile.remnawave_response_types == ()
    assert profile.client_agents == (
        "My custom Android client",
        "Desktop Agent / nightly",
    )


def test_profile_rejects_duplicate_response_type_aliases(tmp_path: Path):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single.json").read_text(
            encoding="utf-8"
        )
    )
    original["remnawave_response_types"] = ["MIHOMO", "MIHOMO"]
    profile_path = tmp_path / "duplicate-response-types.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ManifestError, match="duplicate value"):
        load_profile(profile_path, MANIFESTS)


def test_profile_rejects_duplicate_client_agent_names(tmp_path: Path):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single.json").read_text(
            encoding="utf-8"
        )
    )
    original["client_agents"] = ["Example Client", "example client"]
    profile_path = tmp_path / "duplicate-client-agents.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ManifestError, match="duplicate value"):
        load_profile(profile_path, MANIFESTS)



def test_profiles_cli_shows_response_types_presets_and_delivery_modes(capsys):
    result = main(["--root", str(ROOT), "profiles"])

    assert result == 0
    output = capsys.readouterr().out
    assert "mihomo-foreign-single" in output
    assert "MIHOMO" in output
    assert "CLASH" not in output
    assert "local-rule-providers" in output
    assert "inline-rule-providers" in output
    assert "inline-route-rules" in output
    assert "inline-rules" in output
    assert "single-document" in output
    assert "sidecar-bundle" in output



def test_profile_requires_uppercase_remnawave_response_type_ids(tmp_path: Path):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single.json").read_text(
            encoding="utf-8"
        )
    )
    original["remnawave_response_types"] = ["mihomo"]
    profile_path = tmp_path / "lowercase-response-type.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ManifestError, match="uppercase response-type IDs"):
        load_profile(profile_path, MANIFESTS)



def test_mihomo_inline_profile_is_self_contained():
    profile = get_profile("mihomo-foreign-single-inline")
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {"proxy_name": "MY_EXISTING_PROXY"}
    )
    by_path = {artifact.path: artifact.content for artifact in artifacts}

    assert profile.target == "mihomo"
    assert profile.feature_preset == "inline-rule-providers"
    assert profile.remnawave_response_types == ("MIHOMO",)
    assert len(artifacts) == 1
    assert set(by_path) == {"config.yaml"}

    config = yaml.safe_load(by_path["config.yaml"])
    assert config["proxy-groups"][0]["proxies"] == ["MY_EXISTING_PROXY"]
    assert config["rules"][-1] == "MATCH,PROXY"
    assert set(config["rule-providers"]) == {
        "ads", "bittorrent-trackers", "proxy-selected", "direct-local", "private-reserved"
    }
    assert all(
        provider["type"] == "inline"
        for provider in config["rule-providers"].values()
    )
    assert any(
        rule.startswith("DOMAIN-REGEX,")
        for rule in config["rule-providers"]["bittorrent-trackers"]["payload"]
    )
    assert any(
        rule.startswith("IP-CIDR6,")
        for rule in config["rule-providers"]["private-reserved"]["payload"]
    )


def test_mihomo_profiles_declare_distinct_file_and_inline_presets():
    providers = get_profile("mihomo-foreign-single")
    inline = get_profile("mihomo-foreign-single-inline")

    assert providers.target == inline.target == "mihomo"
    assert providers.feature_preset == "local-rule-providers"
    assert inline.feature_preset == "inline-rule-providers"
    assert providers.remnawave_response_types == ()
    assert inline.remnawave_response_types == ("MIHOMO",)
    assert providers.delivery_mode == "sidecar-bundle"
    assert inline.delivery_mode == "single-document"


def test_profile_rejects_invalid_feature_preset_id(tmp_path: Path):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single.json").read_text(
            encoding="utf-8"
        )
    )
    original["feature_preset"] = "Inline Rules"
    profile_path = tmp_path / "invalid-feature-preset.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ManifestError, match="feature_preset"):
        load_profile(profile_path, MANIFESTS)



def test_sing_box_inline_profile_builds_single_document_without_sidecars():
    profile = get_profile("sing-box-foreign-single-inline")
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {"proxy_name": "MY_CUSTOM_PROXY"}
    )
    by_path = {artifact.path: artifact.content for artifact in artifacts}

    assert len(artifacts) == 1
    assert profile.delivery_mode == "single-document"
    assert profile.remnawave_response_types == ("SINGBOX",)
    config = json.loads(by_path["config.json"])
    assert config["route"]["final"] == "MY_CUSTOM_PROXY"
    assert "rule_set" not in config["route"]
    proxy_rule = next(
        rule for rule in config["route"]["rules"]
        if rule.get("domain_suffix") and rule.get("outbound") == "MY_CUSTOM_PROXY"
    )
    assert proxy_rule["action"] == "route"
    assert any(
        rule.get("action") == "reject" and rule.get("domain_suffix")
        for rule in config["route"]["rules"]
    )
    assert any(
        rule.get("ip_cidr") and rule.get("outbound") == "direct"
        for rule in config["route"]["rules"]
    )


def test_stash_inline_profile_uses_native_domain_and_ip_rules():
    profile = get_profile("stash-foreign-single-inline")
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {"proxy_name": "MY_STASH_PROXY"}
    )
    assert len(artifacts) == 1
    assert profile.delivery_mode == "single-document"
    assert profile.remnawave_response_types == ("STASH",)
    assert profile.feature_preset == "inline-rules"

    config = yaml.safe_load(artifacts[0].content)
    assert config["proxy-groups"][0]["proxies"] == ["MY_STASH_PROXY"]
    assert config["rules"][-1] == "MATCH,PROXY"
    assert "rule-providers" not in config
    assert any(rule.startswith("DOMAIN-REGEX,") for rule in config["rules"])
    assert any(rule.startswith("IP-CIDR6,") for rule in config["rules"])
    assert any(rule.endswith(",REJECT") for rule in config["rules"])
    assert any(rule.endswith(",PROXY") for rule in config["rules"])


@pytest.mark.parametrize(
    ("delivery_mode", "artifact_count", "message"),
    [
        ("single-document", 2, "exactly one artifact"),
        ("sidecar-bundle", 1, "requires a config and sidecar"),
        ("multi-component", 1, "at least two artifacts"),
    ],
)
def test_profile_validates_delivery_mode_artifact_count(
    tmp_path: Path, delivery_mode: str, artifact_count: int, message: str
):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single.json").read_text(
            encoding="utf-8"
        )
    )
    original["delivery_mode"] = delivery_mode
    artifacts = original["artifacts"][:artifact_count]
    if artifact_count == 2:
        artifacts[1]["path"] = "bundle/rules-extra.yaml"
    original["artifacts"] = artifacts
    profile_path = tmp_path / "delivery-profile.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ManifestError, match=message):
        load_profile(profile_path, MANIFESTS)


def test_profile_rejects_unknown_delivery_mode(tmp_path: Path):
    original = json.loads(
        (ROOT / "profiles" / "mihomo-foreign-single-inline.json").read_text(
            encoding="utf-8"
        )
    )
    original["delivery_mode"] = "subscription-magically-bundles-files"
    profile_path = tmp_path / "unknown-delivery-mode.json"
    profile_path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ManifestError, match="delivery_mode"):
        load_profile(profile_path, MANIFESTS)



@pytest.mark.parametrize(
    ("profile_id", "response_type", "target"),
    [
        ("mihomo-remnawave-foreign-single", "MIHOMO", "mihomo"),
        ("stash-remnawave-foreign-single", "STASH", "stash"),
        ("sing-box-remnawave-foreign-single", "SINGBOX", "sing-box"),
        ("xray-remnawave-foreign-single", "XRAY_JSON", "xray"),
    ],
)
def test_remnawave_native_profiles_are_single_document(
    profile_id, response_type, target
):
    profile = get_profile(profile_id)
    values = {"proxy_group": "→ Remnawave", "proxy_name": "→ Remnawave"}
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {
            name: value
            for name, value in values.items()
            if any(name in artifact.variables for artifact in profile.artifacts)
        }
    )

    assert profile.target == target
    assert profile.delivery_mode == "single-document"
    assert profile.remnawave_response_types == (response_type,)
    assert len(artifacts) == 1
    assert artifacts[0].content.strip()


def test_remnawave_mihomo_profile_keeps_both_proxy_insertion_markers():
    profile = get_profile("mihomo-remnawave-foreign-single")
    artifacts = build_profile(profile, MANIFESTS, ROOT, {})
    content = artifacts[0].content

    assert content.count("proxies: # LEAVE THIS LINE!") == 2
    config = yaml.safe_load(content)
    assert config["proxies"] is None
    assert config["proxy-groups"][0]["proxies"] is None


def test_remnawave_stash_profile_keeps_both_proxy_insertion_markers():
    profile = get_profile("stash-remnawave-foreign-single")
    artifacts = build_profile(
        profile, MANIFESTS, ROOT, {"proxy_group": "→ Remnawave"}
    )
    content = artifacts[0].content

    assert content.count("proxies: # LEAVE THIS LINE!") == 2
    config = yaml.safe_load(content)
    assert config["proxies"] is None
    assert config["proxy-groups"][0]["proxies"] is None
    assert config["rules"][-1] == "MATCH,→ Remnawave"



def test_remnawave_response_rule_fragment_selects_the_matching_custom_template():
    fragment_path = (
        ROOT / "integrations" / "remnawave"
        / "response-rules-foreign-single.fragment.json"
    )
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    rules = {rule["responseType"]: rule for rule in fragment["rules"]}

    assert set(rules) == {"MIHOMO", "STASH", "SINGBOX"}
    expected_templates = {
        "MIHOMO": "Mihomo Remnawave Foreign Single",
        "STASH": "Stash Remnawave Foreign Single",
        "SINGBOX": "sing-box Remnawave Foreign Single",
    }
    for response_type, expected_name in expected_templates.items():
        rule = rules[response_type]
        assert rule["enabled"] is True
        assert rule["operator"] == "AND"
        assert rule["conditions"]
        assert rule["responseModifications"]["subscriptionTemplate"] == expected_name
        assert len(rule["name"]) <= 50
        assert len(rule.get("description", "")) <= 250
        condition = rule["conditions"][0]
        assert condition["headerName"].lower() == "user-agent"
        assert condition["operator"] == "REGEX"
        assert isinstance(condition["caseSensitive"], bool)
        re.compile(condition["value"], re.IGNORECASE)


def test_remnawave_response_rule_fragment_does_not_replace_browser_or_fallback():
    fragment_path = (
        ROOT / "integrations" / "remnawave"
        / "response-rules-foreign-single.fragment.json"
    )
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    response_types = {rule["responseType"] for rule in fragment["rules"]}

    assert "BROWSER" not in response_types
    assert "XRAY_BASE64" not in response_types
    assert "CLASH" not in response_types
    assert all(
        "subscriptionTemplate" in rule.get("responseModifications", {})
        for rule in fragment["rules"]
    )



def test_remnawave_template_catalog_matches_profiles_manifests_and_response_rules():
    catalog_path = ROOT / "integrations" / "remnawave" / "template-catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = catalog["templates"]

    assert catalog["schema_version"] == 1
    assert {entry["id"] for entry in entries} == {
        "mihomo-remnawave-foreign-single",
        "stash-remnawave-foreign-single",
        "sing-box-remnawave-foreign-single",
        "xray-remnawave-foreign-single",
    }

    fragment = json.loads(
        (
            ROOT / "integrations" / "remnawave"
            / "response-rules-foreign-single.fragment.json"
        ).read_text(encoding="utf-8")
    )
    response_template_names = {
        rule["responseType"]: rule["responseModifications"]["subscriptionTemplate"]
        for rule in fragment["rules"]
    }

    for entry in entries:
        profile = json.loads((ROOT / entry["profile"]).read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / entry["manifest"]).read_text(encoding="utf-8"))
        template = (ROOT / entry["template"]).read_text(encoding="utf-8")

        assert entry["id"] == profile["id"] == manifest["id"]
        assert entry["display_name"] == profile["name"]
        assert entry["target"] == profile["target"] == manifest["target"]
        assert entry["response_type"] in profile["remnawave_response_types"]
        assert profile["delivery_mode"] == "single-document"
        assert profile["artifacts"][0]["template_id"] == manifest["id"]
        assert profile["artifacts"][0]["path"] == entry["built_artifact"]
        assert entry["response_type"] in {"XRAY_JSON", "MIHOMO", "STASH", "SINGBOX"}
        assert entry["native_validation"] in {
            "mihomo", "sing-box", "xray", "structural-only"
        }

        for insertion in entry["insertion_points"]:
            if insertion["kind"] == "yaml-comment-marker":
                assert insertion["marker"] in template
            elif insertion["kind"] == "json-null-placeholder":
                assert insertion["value"] is None
            elif insertion["kind"] == "json-directive":
                assert insertion["value"] is True

        if entry["response_type"] in response_template_names:
            assert response_template_names[entry["response_type"]] == entry["display_name"]

    assert catalog["validation"]["ci_simulates_panel_injection"] is True
    assert catalog["validation"]["real_panel_staging_test"] is False
    assert "XRAY_JSON" not in catalog["response_rule_fragment"]["selects_templates_for"]
    xray_rule = catalog["xray_json_response_rule"]
    assert xray_rule["response_type"] == "XRAY_JSON"
    assert xray_rule["included_in_generic_response_rule_fragment"] is False
    assert xray_rule["required_response_modifications"] == {
        "subscriptionTemplate": "Xray Remnawave Foreign Single",
        "ignoreHostXrayJsonTemplate": True,
    }
    assert "one rendered config object per resolved host" in xray_rule["output_shape"]

    lookup = catalog["template_lookup_contract"]
    assert lookup["key"] == ["templateType", "name"]
    assert lookup["matching"] == "exact"
    assert lookup["fallback"] == (
        "Default template for the selected response type when the requested template name is not found"
    )
    upstream = catalog["upstream_contract_snapshot"]
    assert upstream["verified_at"] == "2026-12-15"
    assert set(upstream["github_revisions"]) == {
        "remnawave/backend", "remnawave/templates"
    }
    assert all(
        re.fullmatch(r"[0-9a-f]{40}", sha)
        for sha in upstream["github_revisions"].values()
    )
    assert any(
        item.endswith("xray-json.generator.service.ts")
        for item in upstream["verified_files"]
    )



def test_build_remnawave_command_creates_complete_transfer_package(tmp_path, capsys):
    output_dir = tmp_path / "remnawave-package"
    result = main([
        "--root", str(ROOT),
        "build-remnawave",
        "-o", str(output_dir),
    ])

    assert result == 0
    written = capsys.readouterr().out.splitlines()
    expected = {
        "mihomo/mihomo.yaml",
        "stash/stash.yaml",
        "sing-box/sing-box.json",
        "xray/xray.json",
        "response-rules.fragment.json",
        "template-catalog.json",
        "deeplink-registry.json",
        "README.md",
        "STAGING-CHECKLIST.md",
    }
    assert {str(Path(path).relative_to(output_dir)) for path in written} == expected

    mihomo = output_dir / "mihomo" / "mihomo.yaml"
    mihomo_text = mihomo.read_text(encoding="utf-8")
    assert mihomo_text.count("proxies: # LEAVE THIS LINE!") == 2

    stash = output_dir / "stash" / "stash.yaml"
    stash_text = stash.read_text(encoding="utf-8")
    assert stash_text.count("proxies: # LEAVE THIS LINE!") == 2
    assert "MATCH,→ Remnawave" in stash_text

    sing_box = json.loads(
        (output_dir / "sing-box" / "sing-box.json").read_text(encoding="utf-8")
    )
    selector = next(
        item for item in sing_box["outbounds"] if item.get("type") == "selector"
    )
    assert selector["tag"] == "→ Remnawave"
    assert selector["outbounds"] is None

    xray = json.loads(
        (output_dir / "xray" / "xray.json").read_text(encoding="utf-8")
    )
    assert xray["remnawave"] == {"addVirtualHostAsOutbound": True}

    fragment = json.loads(
        (output_dir / "response-rules.fragment.json").read_text(encoding="utf-8")
    )
    assert {rule["responseType"] for rule in fragment["rules"]} == {
        "MIHOMO", "STASH", "SINGBOX"
    }
    catalog = json.loads(
        (output_dir / "template-catalog.json").read_text(encoding="utf-8")
    )
    assert len(catalog["templates"]) == 4
    registry = json.loads(
        (output_dir / "deeplink-registry.json").read_text(encoding="utf-8")
    )
    assert len(registry["clients"]) >= 9
    checklist = (output_dir / "STAGING-CHECKLIST.md").read_text(
        encoding="utf-8"
    )
    assert "real Remnawave Panel" in checklist
    assert "have **not** been performed" in checklist


def test_build_remnawave_command_rejects_output_directory_escape(tmp_path):
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (output_dir / "mihomo").symlink_to(outside, target_is_directory=True)

    result = main([
        "--root", str(ROOT),
        "build-remnawave",
        "-o", str(output_dir),
    ])

    assert result == 2
    assert not list(outside.iterdir())
