# Client and target compatibility matrix

This repository compiles **configuration dialects**, not individual GUI applications or Remnawave response-type labels. Several client applications and several response types can use the same target dialect. Do not fork a backend solely to add another application name.

The Remnawave UI exposes `MIHOMO` and `CLASH` as separate subscription/response types. This does **not** create two independent configuration engines in this repository: both are mapped to the single native `mihomo` target. Different applications may be routed to different Remnawave response types by User-Agent rules, while the generated routing dialect stays Mihomo-compatible.

| Remnawave response type | Target dialect in this repository | Status | Notes |
| --- | --- | --- | --- |
| `XRAY_JSON` | `xray` | Implemented | Xray JSON routing/settings/DNS artifacts; profile: `xray-foreign-single`. |
| `MIHOMO` | `mihomo` | Implemented | Native Mihomo YAML; classical local rule providers; profile: `mihomo-foreign-single`. |
| `CLASH` | `mihomo` | Shared backend | Uses the same Mihomo renderer and rule-provider artifact model; no separate `clash` backend or target. |
| `SINGBOX` | `sing-box` | Implemented | Current sing-box JSON route actions and local source rule-sets; profile: `sing-box-foreign-single`. |
| `STASH` | `stash` | Implemented | Native Stash YAML with local classical rule providers; profile: `stash-foreign-single`. |
| `SINGBOX_LEGACY` | `sing-box-legacy` | Planned | Separate legacy sing-box schema only if its structure/semantics require a distinct serializer. |
| `XRAY_BASE64` | n/a | Out of scope | Subscription transport containing share links, not a standalone routing configuration template. |

## Three separate concepts

- **Target dialect:** the native configuration schema and serializer. `mihomo` is one target.
- **Remnawave response type:** a subscription response label such as `MIHOMO` or `CLASH`. A profile may declare more than one response type.
- **Client agent:** an application name or operator-defined client alias. A profile may list arbitrary names in `client_agents`; the project does not hardcode a fixed application catalogue.

Remnawave's default response rules show why these concepts should not be conflated: User-Agent conditions can route named Clash-family applications through the `MIHOMO` response type while a broader Clash condition can select `CLASH`. That is a response-selection decision, not a reason to maintain another rule compiler.

The exact User-Agent matching regex and rule order remain in Remnawave Response Rules. `client_agents` is descriptive metadata for humans and downstream tooling; it does not generate or modify those regexes.

## Compatibility policy

1. One target ID maps to one native schema and one serializer.
2. Multiple response types and client names may map to the same target.
3. Differences between Mihomo-capable applications should be represented as profile options or feature presets, not by cloning the Mihomo backend.
4. A target transform must reject unsupported matchers rather than silently dropping them or approximating them with broader rules.
5. Native validation must use a pinned version of the actual core. A successful repository build only proves that the project rendered its own declared format.

## Upstream references

- [Remnawave subscription templates](https://docs.rw/learn-en/templates/)
- [Remnawave template catalog](https://github.com/remnawave/templates/blob/main/subscription-templates-list.json)
- [Remnawave default response rules](https://github.com/remnawave/templates/blob/main/remnawave-default/response-rules/srr-default-config.json)
- [Remnawave response-rule response types](https://github.com/remnawave/panel/blob/main/docs/learn-en/routing-rules.md)
