# Client and target compatibility matrix

This repository compiles **configuration dialects**, not individual GUI applications or Remnawave response-type labels. Application names are free-form metadata; the native target determines the serializer.

The important distinction is that many apps branded as “Clash” use the Mihomo core and should receive the Remnawave `MIHOMO` response type. Remnawave's default Response Rules match known Mihomo/Clash-family User-Agents to `MIHOMO`; its separate `CLASH` response type is the legacy Clash-core format. This project does not implement that legacy format and does not create a second Clash renderer. The exact User-Agent rules remain in Remnawave, not here.

| Remnawave response type | Target dialect in this repository | Status | Notes |
| --- | --- | --- | --- |
| `XRAY_JSON` | `xray` | Implemented | Xray JSON routing/settings/DNS fragments; `multi-component` profile `xray-foreign-single`. |
| `MIHOMO` | `mihomo` | Implemented | Current Mihomo YAML; self-contained `inline-rule-providers` profile `mihomo-foreign-single-inline`. |
| `CLASH` | n/a | Out of scope | Legacy Clash-core response format. Modern Clash-branded apps using Mihomo should be routed to `MIHOMO` by Remnawave Response Rules. |
| `SINGBOX` | `sing-box` | Implemented | Current sing-box JSON; self-contained `inline-route-rules` profile `sing-box-foreign-single-inline`. |
| `STASH` | `stash` | Implemented | Stash YAML; self-contained `inline-rule-providers` profile `stash-foreign-single-inline`. |
| `XRAY_BASE64` | n/a | Out of scope | Subscription transport containing share links, not a standalone routing configuration template. |
| `SINGBOX_LEGACY` | n/a | Out of scope | No legacy sing-box response mode is planned. |

## Remnawave-native subscription templates

The repository provides separate profiles that preserve Remnawave's server-injection contract. These are the recommended profiles when uploading a generated document into Remnawave's Templates section.

| Remnawave response type | Profile | Panel integration contract |
| --- | --- | --- |
| XRAY_JSON | xray-remnawave-foreign-single | Uses root remnawave.addVirtualHostAsOutbound; requires Remnawave 2.6.3+. |
| MIHOMO | mihomo-remnawave-foreign-single | Preserves root and proxy-group LEAVE THIS LINE markers; uses inline rule providers. |
| STASH | stash-remnawave-foreign-single | Preserves root and proxy-group LEAVE THIS LINE markers; emits native Stash rules. |
| SINGBOX | sing-box-remnawave-foreign-single | Preserves selector outbound outbounds: null for panel injection. |

To use a custom template, select its name with responseModifications.subscriptionTemplate in the matching ordered Response Rule. See the Remnawave integration instructions and example Response Rule fragment.

## Three separate concepts

- **Target dialect:** the native configuration schema and serializer. `mihomo` is one target.
- **Remnawave response type:** the subscription format selected by the panel. This project supports `XRAY_JSON`, `MIHOMO`, `SINGBOX` and `STASH`; it intentionally excludes legacy `CLASH` and `SINGBOX_LEGACY`.
- **Client agent:** an application name or operator-defined client alias. A profile may list arbitrary names in `client_agents`; the project does not hardcode a fixed application catalogue or generate User-Agent regexes.

Remnawave's response rules are evaluated in order and stop at the first matching rule. The upstream default rules distinguish modern Mihomo-based clients from legacy Clash-core clients. A client name containing “Clash” is not enough to determine the wire format: use the actual core/response type selected by the panel.

## Profile delivery modes

| Delivery mode | Meaning | Remnawave subscription suitability |
| --- | --- | --- |
| `single-document` | Exactly one complete config document; all required routing data is inline. | Suitable as a single response body, subject to template variable/placeholder integration. |
| `sidecar-bundle` | A config plus local rule/provider files. | Not directly deliverable as one subscription response. Requires the consumer to install sidecars, or a separately hosted remote-provider design. |
| `multi-component` | Several config fragments that a downstream integrator must merge. | Not a complete subscription body until assembled. |

## Packaging presets

| Target | Preset | Output | Client/core requirement | Profile |
| --- | --- | --- | --- | --- |
| Mihomo | `local-rule-providers` | Config plus five local YAML provider files. | Consumer must materialize the files under Mihomo's home directory. | `mihomo-foreign-single` |
| Mihomo | `inline-rule-providers` | One YAML document with five `type: inline` classical providers. | Supports single-document delivery; Mihomo must support inline rule providers. | `mihomo-foreign-single-inline` |
| sing-box | `local-source-rule-sets` | Config plus five local source-format JSON rule sets. | Consumer must install all rule-set files at the configured paths. | `sing-box-foreign-single` |
| sing-box | `inline-route-rules` | One JSON document with native action-based rules. | Current sing-box route-rule schema. | `sing-box-foreign-single-inline` |
| Stash | `local-rule-providers` | Config plus five local classical YAML provider files. | Consumer must install files inside Stash's managed resource directory. | `stash-foreign-single` |
| Stash | `inline-rules` | One YAML document with native `DOMAIN-*` / `IP-CIDR*` rules and policy actions. | Uses Stash's ordinary rule list; no inline rule-provider feature required. | `stash-foreign-single-inline` |

For normal Remnawave subscription responses, prefer the `single-document` profiles. Sidecar bundles are retained for manual filesystem deployments and for consumers that explicitly materialize provider files. A multi-file build profile does not mean Remnawave will attach those files to a subscription response.

## Compatibility policy

1. One target ID maps to one native schema and one serializer.
2. Do not fork a backend because client application names differ.
3. Choose a packaging preset based on actual delivery capabilities, not only on the name of the app.
4. A target transform must reject unsupported matchers rather than silently dropping them or approximating them with broader rules.
5. Only add an app/version capability record after that specific build has been tested. Until then, keep `client_agents` descriptive and operator-defined.
6. Native validation must use a pinned version of the actual core. A successful repository build only proves that the project rendered its own declared format.

## Upstream references

- [Remnawave subscription templates](https://docs.rw/learn-en/templates/)
- [Remnawave Response Rules](https://docs.rw/learn-en/routing-rules/)
- [Remnawave default response rules](https://github.com/remnawave/templates/blob/main/remnawave-default/response-rules/srr-default-config.json)
- [Mihomo rule providers](https://wiki.metacubex.one/en/config/rule-providers/)
- [sing-box route rules](https://sing-box.sagernet.org/configuration/route/rule/)
- [Stash rule sets](https://stash.wiki/en/rules/rule-set)
