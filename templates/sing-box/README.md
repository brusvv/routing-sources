# sing-box templates

sing-box uses its own JSON schema and route action model. These templates are not converted Mihomo YAML and do not assume legacy Clash semantics.

The foreign-single route fragment references five local source-format rule-sets:

| Rule set | Source | Route action |
| --- | --- | --- |
| `ads` | `block-ads-telemetry-new.txt` | `reject` |
| `bittorrent-trackers` | `bittorrent-trackers-new.txt` | `route` to `direct` |
| `proxy-selected` | `proxy-selected-new.txt` | `route` to `proxy_name` |
| `direct-local` | `direct-local-new.txt` | `route` to `direct` |
| `private-reserved` | `private-reserved.txt` | `route` to `direct` |

Rule-set source files use the sing-box source format version 1 (the initial format, supported since sing-box 1.8.0). The route `reject` action requires sing-box 1.13.0 or newer. Copy generated JSON files into the consumer config's `./rules/` directory, matching `route.rule_set[].path`. This is a `sidecar-bundle`, not a single Remnawave subscription response.

Build the route fragment:

```bash
routing-sources build sing-box-foreign-single --var proxy_name=proxy
```

Build rule-set files:

```bash
routing-sources build sing-box-ruleset-ads -o dist/sing-box/foreign-single/rules/ads.json
routing-sources build sing-box-ruleset-bittorrent-trackers -o dist/sing-box/foreign-single/rules/bittorrent-trackers.json
routing-sources build sing-box-ruleset-proxy-selected -o dist/sing-box/foreign-single/rules/proxy-selected.json
routing-sources build sing-box-ruleset-direct-local -o dist/sing-box/foreign-single/rules/direct-local.json
routing-sources build sing-box-ruleset-private-reserved -o dist/sing-box/foreign-single/rules/private-reserved.json
```

The supplied proxy outbound and the conventional `direct` outbound must already exist in the consuming configuration. This output is a route fragment, not a complete sing-box configuration. Validate it with the exact sing-box version used by the consumer before deployment.

## Single-document profile

Profile `sing-box-foreign-single-inline` compiles the same source lists directly into `route.rules` and does not declare `route.rule_set` or external rule files. This is the single-document profile for Remnawave's current `SINGBOX` response type.

```bash
routing-sources build-profile sing-box-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/sing-box-inline
```

The existing outbound tag supplied as `proxy_name` must exist in the consuming configuration. The conventional `direct` outbound must also exist.
