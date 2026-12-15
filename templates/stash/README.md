# Stash templates

Stash is a distinct target, even though its configuration is YAML and shares some familiar rule syntax with Mihomo.

The foreign-single profile uses five local classical rule providers. Stash's local provider form uses `behavior`, `format` and `path`; it intentionally does **not** emit Mihomo's `type: file` field.

| Provider | Source | Route action |
| --- | --- | --- |
| `ads` | `block-ads-telemetry-new.txt` | `REJECT` |
| `bittorrent-trackers` | `bittorrent-trackers-new.txt` | `DIRECT` |
| `proxy-selected` | `proxy-selected-new.txt` | `PROXY` |
| `direct-local` | `direct-local-new.txt` | `DIRECT` |
| `private-reserved` | `private-reserved.txt` | `DIRECT` |

The provider files are YAML with a top-level `payload`. The classical behavior retains domain suffix, exact domain, regular-expression and IPv4/IPv6 CIDR rule types. The consuming Stash configuration must already contain the selected proxy/outbound and the conventional `DIRECT`/built-in `REJECT` policies. The sidecar profile is for manual filesystem deployment and does not become a single subscription response unless the consumer installs its provider files separately.

Build the complete bundle:

```bash
routing-sources build-profile stash-foreign-single --var proxy_name=EXISTING_PROXY -o dist/bundles/stash
```

The output contains `config.yaml` and all five files under `rules/`. Merge the fragment into the user's complete Stash configuration and copy the local rule files under its managed resource directory. Stash restricts local provider paths to that resource directory; do not assume arbitrary filesystem paths are permitted.

Validate with the actual Stash app/core version before deployment. This repository's CI validates the generated YAML and bundle relationships but does not execute Stash itself.

## Single-document native rules profile

Profile `stash-foreign-single-inline` emits one YAML config with all source entries expanded directly into Stash's native `rules` list. Domain matchers become `DOMAIN`, `DOMAIN-SUFFIX` and `DOMAIN-REGEX`; IP networks become `IP-CIDR` and `IP-CIDR6`. The policy is included on every generated rule, so no rule-provider files or inline classical providers are required.

```bash
routing-sources build-profile stash-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/stash-inline
```

Stash's documented `type: inline` rule sets are intended for indexed `domain` or `ipcidr` behaviors. This profile deliberately uses the ordinary native routing-rule list instead, preserving regex and exact-domain matchers without relying on inline classical-provider support.

The consuming config must already contain the selected proxy and the conventional `DIRECT`/built-in `REJECT` policies.
