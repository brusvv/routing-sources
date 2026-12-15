# Mihomo templates

Mihomo is a native YAML target. Modern apps with “Clash” in their name that use the Mihomo core should receive Remnawave's `MIHOMO` response type. The separate legacy `CLASH` response format is not generated here.

## Delivery presets

### Inline rule providers — single-document

Profile: `mihomo-foreign-single-inline`

This is the recommended profile for Remnawave subscription responses. It emits one self-contained `config.yaml` and embeds each classical rule provider using `type: inline` and `payload`. It does not depend on files being materialized next to the subscription.

```bash
routing-sources build-profile mihomo-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/mihomo-inline
```

### Local rule providers — sidecar bundle

Profile: `mihomo-foreign-single`

This profile emits `config.yaml` plus five separate YAML provider payloads. Its providers use `type: file` and paths under `./rules/`. It is intended for manual filesystem deployments or consumers that explicitly materialize these sidecar files under Mihomo's HomeDir. A normal Remnawave subscription response does not automatically attach the extra files.

| Provider | Source | Route action |
| --- | --- | --- |
| `ads` | `block-ads-telemetry-new.txt` | `REJECT` |
| `bittorrent-trackers` | `bittorrent-trackers-new.txt` | `DIRECT` |
| `proxy-selected` | `proxy-selected-new.txt` | `PROXY` |
| `direct-local` | `direct-local-new.txt` | `DIRECT` |
| `private-reserved` | `private-reserved.txt` | `DIRECT` |

```bash
routing-sources build-profile mihomo-foreign-single --var proxy_name=EXISTING_PROXY -o dist/bundles/mihomo
```

Both presets use the same source lists and produce identical route decisions. The consumer must supply the actual proxy and review rule order before deployment. Both config fragments assume that proxy/outbound exists in the complete consumer config.
