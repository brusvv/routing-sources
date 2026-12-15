"""Validate the evidence-based Remnawave deep-link registry."""

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from routing_sources.cli import main


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "integrations" / "remnawave" / "deeplink-registry.json"

CURRENT_TEMPLATE_ENGINE_KEYS = {
    "USERNAME",
    "SUBSCRIPTION_LINK",
    "HAPP_CRYPT3_LINK",
    "HAPP_CRYPT4_LINK",
    "INCY_CRYPT1_LINK",
}
PLANNED_TEMPLATE_ENGINE_KEYS = {
    "SUBSCRIPTION_LINK_ENCODED",
    "USERNAME_ENCODED",
}


def load_registry():
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def placeholders(template: str) -> set[str]:
    return set(re.findall(r"\{\{([A-Z0-9_]+)\}\}", template))


def test_deeplink_registry_has_unique_clients_and_valid_schemes():
    registry = load_registry()
    clients = registry["clients"]
    ids = [client["id"] for client in clients]

    assert registry["schema_version"] == 1
    assert len(ids) == len(set(ids))

    for client in clients:
        parsed = urlsplit(client["deeplink_template"])
        assert parsed.scheme
        assert parsed.scheme == parsed.scheme.lower()
        assert "{{SUBSCRIPTION_LINK" in client["deeplink_template"]
        assert client["uri_component"]
        assert client["encoding"]
        assert client["evidence"]
        assert client["template_engine_status"] in {
            "ready",
            "ready-for-standard-remnawave-url",
            "requires-encoded-placeholder",
        }


def test_only_currently_supported_placeholders_are_marked_ready():
    registry = load_registry()
    for client in registry["clients"]:
        used = placeholders(client["deeplink_template"])
        if client["template_engine_status"] in {
            "ready",
            "ready-for-standard-remnawave-url",
        }:
            assert used <= CURRENT_TEMPLATE_ENGINE_KEYS
        else:
            assert used & PLANNED_TEMPLATE_ENGINE_KEYS


def test_deeplink_placeholders_are_known_and_match_encoding_contract():
    registry = load_registry()
    known_placeholders = CURRENT_TEMPLATE_ENGINE_KEYS | PLANNED_TEMPLATE_ENGINE_KEYS

    for client in registry["clients"]:
        used = placeholders(client["deeplink_template"])
        assert used <= known_placeholders, client["id"]

        if client["encoding"].startswith("percent-encode"):
            assert "SUBSCRIPTION_LINK_ENCODED" in used, client["id"]
            assert "SUBSCRIPTION_LINK" not in used, client["id"]
        else:
            assert "SUBSCRIPTION_LINK" in used, client["id"]
            assert "SUBSCRIPTION_LINK_ENCODED" not in used, client["id"]


def test_query_value_deeplinks_require_encoded_subscription_placeholder():
    registry = load_registry()
    query_clients = [
        client for client in registry["clients"]
        if client["uri_component"].startswith("query:")
    ]

    for client in query_clients:
        if client["encoding"].startswith("percent-encode"):
            assert "{{SUBSCRIPTION_LINK_ENCODED}}" in client["deeplink_template"]


def test_percent_encoded_query_deeplinks_preserve_the_entire_subscription_url():
    registry = load_registry()
    subscription_url = (
        "https://sub.example.test/base/path/uuid"
        "?token=abc%2Fdef&profile=one%26two#fragment"
    )

    for client in registry["clients"]:
        if not client["encoding"].startswith("percent-encode"):
            continue

        template = client["deeplink_template"]
        assert "{{SUBSCRIPTION_LINK_ENCODED}}" in template
        rendered = template.replace(
            "{{SUBSCRIPTION_LINK_ENCODED}}",
            quote(subscription_url, safe=""),
        )
        parsed = urlsplit(rendered)
        query = parse_qs(parsed.query, keep_blank_values=True)

        assert query.get("url") == [subscription_url], client["id"]
        assert "{{" not in rendered and "}}" not in rendered
        assert "&profile=one" not in parsed.query, client["id"]
        assert "#fragment" not in parsed.fragment, client["id"]


def test_clash_uri_scheme_is_not_a_legacy_response_type_alias():
    registry = load_registry()
    clients = {client["id"]: client for client in registry["clients"]}

    assert urlsplit(clients["clash-verge-rev"]["deeplink_template"]).scheme == "clash"
    assert clients["clash-verge-rev"]["response_type"] == "MIHOMO"
    assert all(
        client.get("response_type") != "CLASH"
        for client in registry["clients"]
    )
    assert all(
        client.get("response_type") != "SINGBOX_LEGACY"
        for client in registry["clients"]
    )


def test_remnawave_formatter_capabilities_are_explicit():
    integration = load_registry()["integration"]
    formatter = integration["current_template_engine"]

    assert formatter["percent_encoding"] is False
    assert "SUBSCRIPTION_LINK" in formatter["supported_placeholders"]
    assert "SUBSCRIPTION_LINK_ENCODED" not in formatter["supported_placeholders"]
    assert set(integration["recommended_template_engine_extensions"]) == {
        "SUBSCRIPTION_LINK_ENCODED",
        "USERNAME_ENCODED",
    }



def test_platforms_and_source_snapshot_are_explicit():
    registry = load_registry()
    allowed_platforms = {
        "ios", "android", "windows", "linux", "macos", "androidTV", "appleTV"
    }

    snapshot = registry["review_snapshot"]
    assert snapshot["verified_at"] == registry["updated"]
    assert all(
        re.fullmatch(r"[0-9a-f]{40}", sha)
        for sha in snapshot["github_revisions"].values()
    )

    for client in registry["clients"]:
        platforms = client["platforms"]
        assert platforms
        assert len(platforms) == len(set(platforms))
        assert set(platforms) <= allowed_platforms


def test_karing_platforms_match_upstream_supported_platforms():
    registry = load_registry()
    karing = next(client for client in registry["clients"] if client["id"] == "karing")

    assert set(karing["platforms"]) == {
        "android", "ios", "windows", "linux", "macos", "appleTV"
    }



def test_deeplinks_cli_filters_by_platform_without_rendering_secrets(capsys):
    result = main([
        "--root", str(ROOT), "deeplinks", "--platform", "android"
    ])

    assert result == 0
    output = capsys.readouterr().out
    assert "happ" in output
    assert "sing-box-for-android" in output
    assert "v2rayng" in output
    assert "Fallback Base64" in output
    assert "Sing-box clients" in output
    assert "stash" not in output
    assert "{{SUBSCRIPTION_LINK_ENCODED}}" in output
    assert "shortUuid" not in output


def test_deeplinks_cli_can_emit_machine_readable_json(capsys):
    result = main([
        "--root", str(ROOT), "deeplinks", "--platform", "android", "--json"
    ])

    assert result == 0
    records = json.loads(capsys.readouterr().out)
    assert records
    assert all("android" in item["platforms"] for item in records)
    assert all("deeplink_template" in item for item in records)


def test_deeplinks_cli_filters_by_template_engine_status(capsys):
    result = main([
        "--root", str(ROOT),
        "deeplinks",
        "--status",
        "requires-encoded-placeholder"
    ])

    assert result == 0
    output = capsys.readouterr().out
    assert "clash-verge-rev" in output
    assert "stash" in output
    assert "happ" not in output



def test_default_response_rule_mapping_is_explicit_and_never_uses_legacy_aliases():
    registry = load_registry()
    clients = {client["id"]: client for client in registry["clients"]}

    assert clients["clash-verge-rev"]["response_type"] == "MIHOMO"
    assert clients["clash-verge-rev"]["default_response_rule"] == "Mihomo Clients"
    assert clients["karing"]["response_type"] == "SINGBOX"
    assert clients["karing"]["default_response_rule"] == "Sing-box clients"
    assert clients["happ"]["response_type"] == "XRAY_BASE64"
    assert clients["happ"]["default_response_rule"] == "Fallback Base64"
    assert clients["hiddify"]["response_type"] == "XRAY_BASE64"
    assert clients["hiddify"]["default_response_rule"] == "Fallback Base64"
    assert clients["hiddify"]["remnawave_default_app_block"] == "vpn4tv"
    assert clients["hiddify"]["deeplink_template"] == (
        "hiddify://import/{{SUBSCRIPTION_LINK}}"
    )
    assert clients["v2rayng"]["response_type"] == "XRAY_BASE64"
    assert clients["v2rayng"]["default_response_rule"] == "Fallback Base64"
    assert all(
        client["default_response_rule"]
        for client in registry["clients"]
    )



def test_shared_clash_scheme_collision_is_explicit():
    registry = load_registry()
    shared = {
        item["scheme"]: item for item in registry["shared_uri_schemes"]
    }
    clash = shared["clash"]

    assert set(clash["clients"]) == {
        "clash-verge-rev", "stash", "karing", "flclashx"
    }
    assert clash["preferred_app_specific_schemes"] == {
        "stash": "stash://",
        "karing": "karing://",
        "flclashx": "flclashx://",
    }


def test_v2rayng_deeplink_uses_documented_install_config_path():
    registry = load_registry()
    v2rayng = next(client for client in registry["clients"] if client["id"] == "v2rayng")

    assert v2rayng["deeplink_template"].startswith(
        "v2rayng://install-config/?url="
    )
