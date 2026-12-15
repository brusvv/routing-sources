# Mihomo templates

Mihomo has a native YAML backend. Do not treat this output as legacy Clash YAML or sing-box JSON.

The foreign-single profile is a configuration fragment intended to be merged into a user's complete Mihomo config. It defines a small proxy group and references five separately generated local file providers:

| Provider | Source | Route action |
| --- | --- | --- |
| `ads` | `block-ads-telemetry-new.txt` | `REJECT` |
| `bittorrent-trackers` | `bittorrent-trackers-new.txt` | `DIRECT` |
| `proxy-selected` | `proxy-selected-new.txt` | `PROXY` |
| `direct-local` | `direct-local-new.txt` | `DIRECT` |
| `private-reserved` | `private-reserved.txt` | `DIRECT` |

The provider payloads use Mihomo's `classical` behavior and YAML format. Copy them into the consumer config's `./rules/` directory, matching the paths in `rule-providers`. Paths are relative to the Mihomo home/config directory and must be writable/readable there.

Build the config fragment:

```bash
routing-sources build mihomo-foreign-single --var proxy_name=EXISTING_PROXY
```

Build provider files:

```bash
routing-sources build mihomo-provider-ads -o dist/mihomo/foreign-single/rules/ads.yaml
routing-sources build mihomo-provider-bittorrent-trackers -o dist/mihomo/foreign-single/rules/bittorrent-trackers.yaml
routing-sources build mihomo-provider-proxy-selected -o dist/mihomo/foreign-single/rules/proxy-selected.yaml
routing-sources build mihomo-provider-direct-local -o dist/mihomo/foreign-single/rules/direct-local.yaml
routing-sources build mihomo-provider-private-reserved -o dist/mihomo/foreign-single/rules/private-reserved.yaml
```

The consumer must supply the actual proxy and review rule order before deployment. This output is a fragment, not a complete standalone Mihomo config.
