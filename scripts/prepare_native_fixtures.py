"""Prepare complete, offline fixtures for pinned native core validators."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BUNDLES = ROOT / "dist" / "bundles"
OUTPUT = ROOT / "dist" / "native-fixtures"


def _read_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _copy_bundle(name: str) -> Path:
    source = BUNDLES / name
    if not source.is_dir():
        raise SystemExit(f"Missing generated bundle: {source}")
    destination = OUTPUT / name
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
    return destination


def prepare_xray() -> None:
    bundle = BUNDLES / "xray"
    rules = _read_json(bundle / "routing" / "rules.json")
    routing_settings = _read_json(bundle / "routing" / "settings.json")
    dns = _read_json(bundle / "dns" / "config.json")

    config = {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "tag": "native-test-in",
                "listen": "127.0.0.1",
                "port": 10085,
                "protocol": "socks",
                "settings": {"auth": "noauth", "udp": True},
            }
        ],
        "outbounds": [
            {"tag": "direct", "protocol": "freedom", "settings": {}},
            {"tag": "block", "protocol": "blackhole", "settings": {}},
            {"tag": "dns-out", "protocol": "dns", "settings": {}},
            {"tag": "proxy", "protocol": "freedom", "settings": {}},
        ],
        "routing": {
            **routing_settings,
            "rules": rules,
            "balancers": [{"tag": "proxy", "selector": ["proxy"]}],
        },
        "dns": dns,
    }
    _write_json(OUTPUT / "xray" / "config.json", config)


def prepare_mihomo_bundle(bundle_name: str) -> None:
    bundle = _copy_bundle(bundle_name)
    config_path = bundle / "config.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise SystemExit(f"Generated Mihomo config must be a YAML object: {bundle_name}")

    group = next(
        (
            item for item in config.get("proxy-groups", [])
            if item.get("name") == "PROXY"
        ),
        None,
    )
    if group is None or group.get("proxies") != ["EXISTING_PROXY"]:
        raise SystemExit(
            f"Mihomo fixture expects EXISTING_PROXY in bundle: {bundle_name}"
        )

    config["proxies"] = [
        {
            "name": "EXISTING_PROXY",
            "type": "socks5",
            "server": "127.0.0.1",
            "port": 1080,
        }
    ]
    config_path.write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def prepare_mihomo() -> None:
    prepare_mihomo_bundle("mihomo")
    prepare_mihomo_bundle("mihomo-inline")


def prepare_sing_box_bundle(bundle_name: str) -> None:
    bundle = _copy_bundle(bundle_name)
    config_path = bundle / "config.json"
    config = _read_json(config_path)
    proxy_tag = config.get("route", {}).get("final")
    if not isinstance(proxy_tag, str) or not proxy_tag:
        raise SystemExit(
            f"sing-box fixture requires route.final to reference a proxy tag: {bundle_name}"
        )

    config["inbounds"] = [
        {
            "type": "mixed",
            "tag": "native-test-in",
            "listen": "127.0.0.1",
            "listen_port": 10086,
        }
    ]
    config["outbounds"] = [
        {"type": "direct", "tag": "direct"},
        {"type": "direct", "tag": proxy_tag},
    ]
    _write_json(config_path, config)


def prepare_sing_box() -> None:
    prepare_sing_box_bundle("sing-box")
    prepare_sing_box_bundle("sing-box-inline")


def prepare_mihomo_remnawave() -> None:
    bundle = _copy_bundle("mihomo-remnawave")
    config_path = bundle / "mihomo.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    group = next(
        (
            item for item in config.get("proxy-groups", [])
            if item.get("name") == "→ Remnawave"
        ),
        None,
    )
    if group is None:
        raise SystemExit("Remnawave Mihomo fixture is missing the injected proxy group")

    dummy = {
        "name": "NATIVE_TEST_PROXY",
        "type": "socks5",
        "server": "127.0.0.1",
        "port": 1080,
    }
    config["proxies"] = [dummy]
    group["proxies"] = ["NATIVE_TEST_PROXY"]
    config_path.write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    destination = OUTPUT / "mihomo-remnawave"
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(bundle, destination)


def prepare_sing_box_remnawave() -> None:
    bundle = _copy_bundle("sing-box-remnawave")
    config_path = bundle / "sing-box.json"
    config = _read_json(config_path)
    selector = next(
        (
            item for item in config.get("outbounds", [])
            if item.get("type") == "selector"
        ),
        None,
    )
    if selector is None or selector.get("outbounds") is not None:
        raise SystemExit(
            "Remnawave sing-box fixture requires selector outbounds: null"
        )
    selector["outbounds"] = ["native-test-proxy"]
    config["outbounds"].append(
        {"type": "direct", "tag": "native-test-proxy"}
    )
    config["inbounds"] = [
        {
            "type": "mixed",
            "tag": "native-test-in",
            "listen": "127.0.0.1",
            "listen_port": 10086,
        }
    ]
    _write_json(config_path, config)
    destination = OUTPUT / "sing-box-remnawave"
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(bundle, destination)


def prepare_xray_remnawave() -> None:
    bundle = _copy_bundle("xray-remnawave")
    config_path = bundle / "xray.json"
    config = _read_json(config_path)
    directive = config.pop("remnawave", None)
    if directive != {"addVirtualHostAsOutbound": True}:
        raise SystemExit("Remnawave Xray fixture lost its virtual-host outbound directive")
    config["outbounds"].insert(
        0,
        {
            "tag": "proxy",
            "protocol": "freedom",
            "settings": {},
        },
    )
    _write_json(config_path, config)
    destination = OUTPUT / "xray-remnawave"
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(bundle, destination)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    prepare_xray()
    prepare_mihomo()
    prepare_sing_box()
    prepare_mihomo_remnawave()
    prepare_sing_box_remnawave()
    prepare_xray_remnawave()
    print(f"Native validation fixtures prepared under {OUTPUT}")


if __name__ == "__main__":
    main()
