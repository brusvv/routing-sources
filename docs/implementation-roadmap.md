# Implementation roadmap

Last updated: 2026-12-15

## Scope decisions

- Remnawave `MIHOMO` and `CLASH` response types map to one `mihomo` target. There is no separate Clash renderer.
- Current `SINGBOX` is supported. `SINGBOX_LEGACY` is out of scope and must not be added as a target or profile.
- Stash remains a distinct target because its local provider schema differs from Mihomo.
- Client application names are operator-defined profile metadata. Do not hardcode a closed list of agents or generate User-Agent regexes in this repository; those belong to Remnawave Response Rules / the consumer project.

## Completed

- [x] Typed, target-neutral source-rule IR with source provenance and line numbers.
- [x] Native template backends: Xray JSON, Mihomo YAML, current sing-box JSON and Stash YAML.
- [x] Separate Mihomo response-type aliases `MIHOMO` and `CLASH` over one target.
- [x] Multi-artifact profile assembly with safe output-path validation.
- [x] Mihomo `local-rule-providers` preset (config plus five sidecar payloads).
- [x] Mihomo `inline-rules` preset (one self-contained YAML document).
- [x] Custom `client_agents` names and profile-level `feature_preset` metadata.
- [x] Checksum-pinned native validation for Xray 26.11.9, Mihomo 1.19.35 and sing-box 1.14.9.
- [x] Cross-target first-match behavior fixtures for domain suffix, exact and regex matchers, IPv4/IPv6 CIDRs, policy precedence and default routing.
- [x] Cross-check that Mihomo inline and local-provider presets produce the same route actions.
- [x] Corrected doubled backslash escapes in BitTorrent tracker regular expressions and removed an unscoped Mihomo-only tracker rule.

## Known validation limits

- Stash YAML and provider structure are covered by repository tests, but CI does not claim native Stash validation because the upstream Stash documentation does not describe a portable Linux config-check command.
- Behavioral fixtures evaluate the compiled rule structures against representative examples. They are a policy-contract evaluator, not a complete packet-level simulator for each native core.
- Xray's BitTorrent-protocol and UDP/443 rules are intentional target-specific rules; they are not silently copied to other targets.
- Local-provider presets require the consumer to distribute the provider files and preserve their relative paths. For single-document subscription consumers, use the Mihomo inline preset.

## Next work

1. **Client capability evidence:** add an operator-editable compatibility record only when a specific app and version has been tested. Record supported packaging mode, regex support, IPv6 CIDR support and local sidecar-file behavior. Keep the names free-form.
2. **Subscription integration contract:** decide how sidecar rule files are delivered to Remnawave clients. Support local files only where the consumer actually materializes them; otherwise use inline rules or a documented remote-provider URL contract.
3. **Stash delivery preset:** evaluate whether a self-contained Stash rules profile is needed for subscription-only consumers; do not assume local paths survive a subscription import.
4. **Native Stash validation:** revisit if a documented and automatable upstream validator becomes available.
5. **Runtime route probes:** add opt-in integration checks using local stub services once they can be run without external network access or live proxy credentials.

Do not add legacy Clash or legacy sing-box targets as a shortcut for client compatibility. Extend a target's tested feature presets instead.
