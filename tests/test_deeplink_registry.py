"""Validate the evidence-based Remnawave deep-link registry."""

import json
import re
from pathlib import Path
from urllib.parse import urlsplit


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


def test_query_value_deeplinks_require_encoded_subscription_placeholder():
    registry = load_registry()
    query_clients = [
        client for client in registry["clients"]
        if client["uri_component"].startswith("query:")
    ]

    for client in query_clients:
        if client["encoding"].startswith("percent-encode"):
            assert "{{SUBSCRIPTION_LINK_ENCODED}}" in client["deeplink_template"]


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
