import json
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
        "stash-foreign-single",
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



def test_mihomo_profile_maps_both_remnawave_types_to_one_target():
    profile = get_profile("mihomo-foreign-single")

    assert profile.target == "mihomo"
    assert profile.remnawave_response_types == ("MIHOMO", "CLASH")
    assert profile.client_agents == ()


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
    assert profile.remnawave_response_types == ("MIHOMO", "CLASH")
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



def test_profiles_cli_shows_mihomo_and_clash_aliases(capsys):
    result = main(["--root", str(ROOT), "profiles"])

    assert result == 0
    output = capsys.readouterr().out
    assert "mihomo-foreign-single" in output
    assert "MIHOMO,CLASH" in output
    assert "local-rule-providers" in output
    assert "inline-rules" in output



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
    assert profile.feature_preset == "inline-rules"
    assert profile.remnawave_response_types == ("MIHOMO", "CLASH")
    assert len(artifacts) == 1
    assert set(by_path) == {"config.yaml"}

    config = yaml.safe_load(by_path["config.yaml"])
    assert "rule-providers" not in config
    assert config["proxy-groups"][0]["proxies"] == ["MY_EXISTING_PROXY"]
    assert config["rules"][-1] == "MATCH,PROXY"
    assert any(rule.startswith("DOMAIN-REGEX,") for rule in config["rules"])
    assert any(rule.startswith("IP-CIDR6,") for rule in config["rules"])


def test_mihomo_profiles_declare_distinct_file_and_inline_presets():
    providers = get_profile("mihomo-foreign-single")
    inline = get_profile("mihomo-foreign-single-inline")

    assert providers.target == inline.target == "mihomo"
    assert providers.feature_preset == "local-rule-providers"
    assert inline.feature_preset == "inline-rules"
    assert providers.remnawave_response_types == inline.remnawave_response_types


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
