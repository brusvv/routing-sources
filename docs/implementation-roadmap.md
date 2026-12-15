# Implementation roadmap

Last updated: 2026-12-15

## Scope decisions

- Modern Clash-branded apps that use Mihomo are served through Remnawave's `MIHOMO` response type. The separate legacy `CLASH` format is out of scope; there is no Clash backend.
- Current `SINGBOX` is supported. `SINGBOX_LEGACY` is out of scope and must not be added as a target or profile.
- Stash remains a distinct target because its configuration and provider schema differ from Mihomo.
- Client application names are operator-defined profile metadata. Do not hardcode a closed list of agents or generate User-Agent regexes in this repository; those belong to Remnawave Response Rules / the consumer project.

## Completed

- [x] Typed, target-neutral source-rule IR with source provenance and line numbers.
- [x] Native template backends: Xray JSON, Mihomo YAML, current sing-box JSON and Stash YAML.
- [x] Multi-artifact profile assembly with safe output-path validation and explicit `delivery_mode`.
- [x] Mihomo `local-rule-providers` sidecar bundle.
- [x] Mihomo `inline-rule-providers` single-document profile using `type: inline`.
- [x] sing-box `local-source-rule-sets` sidecar bundle.
- [x] sing-box `inline-route-rules` single-document profile using native action-based rules.
- [x] Stash `local-rule-providers` sidecar bundle.
- [x] Stash `inline-rules` single-document profile using native domain/IP routing rules (no inline classical provider assumption).
- [x] Custom `client_agents` names and profile-level `feature_preset` metadata.
- [x] Remnawave compatibility metadata restricted to single-response profiles; sidecar bundles are not presented as directly deliverable subscriptions.
- [x] Checksum-pinned native validation for Xray 26.11.9, Mihomo 1.19.35 and sing-box 1.14.9.
- [x] Cross-target first-match behavior fixtures for domain suffix, exact and regex matchers, IPv4/IPv6 CIDRs, policy precedence and default routing.
- [x] Cross-check that sidecar and single-document profiles produce the same routing actions for Mihomo, sing-box and Stash.
- [x] Corrected doubled backslash escapes in BitTorrent tracker regular expressions and removed an unscoped Mihomo-only tracker rule.
- [x] Evidence-based Remnawave app deeplink registry for Happ, Hiddify, Stash, Clash Verge Rev, Karing, SFA, FlClashX, Prizrak-Box and v2rayNG.
- [x] Distinguished URI schemes from Remnawave response types (for example `clash://` imports a Mihomo profile and does not imply legacy `CLASH`).
- [x] Documented the current Remnawave subscription-page formatter and its lack of percent-encoded placeholders; recorded the upstream type-package + frontend change proposal.
- [x] Added `routing-sources deeplinks` with platform/status filtering and JSON output; templates remain placeholders and never contain user subscription secrets.
- [x] Added Remnawave-native single-document profiles for MIHOMO, STASH, SINGBOX and XRAY_JSON, keeping the panel's proxy/outbound injection markers intact.
- [x] Added a Response Rule fragment to select the named templates via responseModifications.subscriptionTemplate.
- [x] Added CI fixtures that simulate Remnawave proxy injection and run pinned native validators for Mihomo, sing-box and Xray.
- [x] Added a machine-readable Remnawave template catalog linking profiles, manifests, insertion points, response types and native-validation coverage.
- [x] Added `routing-sources build-remnawave` to build all four templates and supporting integration files into one transfer package.
- [x] Bundled a real-Panel staging checklist and documented that simulated CI injection is not a substitute for testing the Panel backend.
- [x] Verified the backend's exact template lookup by (templateType, name) and its silent fallback to the type's `Default` template; pinned the upstream contract snapshot.
- [x] Documented Xray JSON's per-host config-array response and the host-level template override; recorded that `ignoreHostXrayJsonTemplate: true` is required when the Response Rule must force the shared template.
- [x] Added round-trip contract tests proving percent-encoded deeplink query values preserve a complete subscription URL containing reserved characters without splitting the outer URI query.
- [x] Enforced a closed placeholder vocabulary and mutual exclusivity between raw URL placeholders and percent-encoded query-value placeholders in the Deeplink Registry.

## Known validation limits

- Stash YAML and provider structure are covered by repository tests, but CI does not claim native Stash validation because the upstream Stash documentation does not describe a portable Linux config-check CLI.
- Behavioral fixtures evaluate the compiled rule structures against representative examples. They are a policy-contract evaluator, not a complete packet-level simulator for each native core.
- Xray's BitTorrent-protocol and UDP/443 rules are intentional target-specific rules; they are not silently copied to other targets.
- Sidecar bundles require a consumer to materialize the external files. Remnawave's ordinary subscription response is one selected template/body; it does not automatically package several build outputs into a single client subscription.
- Modern apps whose names contain “Clash” may still consume Mihomo format; Remnawave's default Response Rules are the place to map their User-Agent to `MIHOMO`. Legacy `CLASH` response format is not implemented.

## Next work

1. **Real Remnawave staging test:** use the bundled checklist to create the four named templates in a test panel, attach the Response Rule fragment, and compare panel-rendered output to the CI-injected fixtures. This is the remaining proof of the backend's actual insertion behavior.
2. **Remnawave deeplink enablement:** coordinate the encoded-placeholder extension in remnawave/backend and remnawave/subscription-page; test in real browser/device environments. Keep copy-link/QR fallbacks and never auto-open links.
3. **Client capability evidence:** add a client/version capability record only after actual app/version tests; include response type, deeplink import behavior, regex support and IPv6 CIDR support.
4. **Remote-provider option:** only add it once a stable hosting/release contract exists. Do not invent a URL or assume files are hosted.
5. **Native Stash validation:** revisit if a documented and automatable upstream validator becomes available.
6. **Runtime route probes:** add opt-in integration checks using local stub services.

Do not add legacy Clash or legacy sing-box targets as a shortcut for client compatibility. Extend an existing target's tested feature presets instead.
