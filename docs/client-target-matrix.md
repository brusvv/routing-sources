# Client and target compatibility matrix

This repository compiles **configuration dialects**, not individual GUI applications. A client application is selected by Remnawave's response rules (for example, request User-Agent); several applications may consume the same target dialect. Do not fork a backend solely to add another application name.

The current Remnawave template catalog and response-rule schema distinguish the following template response types:

| Remnawave response type | Target dialect in this repository | Status | Notes |
| --- | --- | --- | --- |
| `XRAY_JSON` | `xray` | Implemented | Xray JSON routing/settings/DNS artifacts; profile: `xray-foreign-single`. |
| `MIHOMO` | `mihomo` | Implemented | Native Mihomo YAML; classical local rule providers; profile: `mihomo-foreign-single`. |
| `SINGBOX` | `sing-box` | Implemented | Current sing-box JSON route actions and local source rule-sets; profile: `sing-box-foreign-single`. |
| `CLASH` | `clash-legacy` | Planned, compatibility-only | Keep separate from Mihomo. Original Clash is discontinued; do not assume Mihomo-only fields or rule-provider formats. |
| `STASH` | `stash` | Implemented | Native Stash YAML with local classical rule providers; profile: `stash-foreign-single`. |
| `SINGBOX_LEGACY` | `sing-box-legacy` | Planned | Separate legacy sing-box schema; do not alias it to current `SINGBOX`. |
| `XRAY_BASE64` | n/a | Out of scope | Subscription transport containing share links, not a standalone routing configuration template. |

## Client agent names versus target dialects

A client agent is an application identity such as a User-Agent prefix or a name chosen by the operator. A target dialect is the format returned by Remnawave and accepted by the underlying core. Multiple agents can map to one dialect:

- Current Mihomo-based clients should normally use the `MIHOMO` response type, even when their product name contains “Clash”.
- Legacy clients explicitly requiring the original Clash core may use `CLASH`, but only with the compatibility limits of that old core.
- Stash clients use `STASH`; a Stash YAML file is not a Mihomo config.
- Current and legacy sing-box subscriptions use different response types and must keep separate schemas.

The application-to-response-type mapping belongs in the consumer's Remnawave Response Rules, not in the source-list compiler. An operator can add or rename an agent rule without changing the source parser or native target adapter.

## Compatibility policy

1. One target ID maps to one native schema and one serializer.
2. Similar syntax does not imply identical semantics. In particular, Mihomo and original Clash remain separate targets.
3. A target transform must reject unsupported matchers rather than silently dropping them or approximating them with broader rules.
4. Every profile records its target, required variables and artifact paths; applications are free to use descriptive profile names.
5. Native validation must use a pinned version of the actual core. A successful repository build only proves that the project rendered its own declared format.

## Upstream references

- [Remnawave subscription templates](https://docs.rw/learn-en/templates/)
- [Remnawave template catalog](https://github.com/remnawave/templates/blob/main/subscription-templates-list.json)
- [Remnawave default response rules](https://github.com/remnawave/templates/blob/main/remnawave-default/response-rules/srr-default-config.json)
- [Remnawave response-rule response types](https://github.com/remnawave/panel/blob/main/docs/learn-en/routing-rules.md)
- [Original Clash project](https://github.com/Dreamacro/clash)
