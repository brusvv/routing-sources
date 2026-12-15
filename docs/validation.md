# Validation contract

## Repository-level validation

1. Load and validate every template manifest.
2. Parse JSON/YAML using safe parsers and emit the manifest-declared format.
3. Reject duplicate template IDs and unsupported manifest/variable types.
4. Resolve templates and source includes from the repository root only.
5. Reject missing files, path traversal and unresolved placeholders.
6. Preserve source line ordering and duplicates in v0.1.
7. Parse domain matchers and CIDRs into typed records with source path and 1-based line provenance before target-specific serialization.
8. Validate required JSON paths and required tags declared by the manifest.
9. Emit deterministic JSON/YAML with stable formatting.
10. Validate each Mihomo classical provider payload and each sing-box source-format rule-set separately from the route fragment.
11. Run the cross-target behavioral policy fixtures over the compiled outputs, checking first-match order, domain suffix/exact/regex semantics, CIDRs and expected routing actions.
12. Keep build generation offline and read-only with respect to source files.

## Target-native validation

Repository-level validation is not a replacement for target-core validation. CI pins Xray `v26.11.9`, Mihomo `v1.19.35` and sing-box `v1.14.9`; these pins are explicit and updated deliberately.

- Xray: CI assembles the routing, DNS and settings fragments into a complete fixture and runs `xray run -test -c` with a pinned Xray release.
- Mihomo: CI adds a stub outbound to both the local-provider and inline-provider profiles and runs `mihomo -t -f` with a pinned Mihomo release; the inline profile is one self-contained subscription document.
- sing-box: CI adds stub inbound/outbounds and runs `sing-box check -c` with a pinned current sing-box release for both local source-rule-set and self-contained inline-route-rule profiles.
- Stash: repository tests validate the local-file classical provider format and the single-document profile's native `DOMAIN`, `DOMAIN-SUFFIX`, `DOMAIN-REGEX`, `IP-CIDR` and `IP-CIDR6` rules. Stash inline rule sets are documented for indexed `domain`/`ipcidr` behavior, not used here for `classical`; the single-document profile therefore emits ordinary native routing rules. The official Stash documentation does not document a portable Linux config-check CLI, so CI must not label YAML parsing as native Stash validation. Modern Clash-branded clients using Mihomo should receive the Remnawave `MIHOMO` response type; legacy `CLASH` is out of scope.
- `tests/test_routing_behavior.py` evaluates the generated Xray, both Mihomo packaging presets (local providers and inline), current sing-box and Stash artifacts against the same representative domain/IP fixtures. It checks ordered first-match decisions and common policy parity, and asserts that Mihomo's two presets produce identical routing actions. Xray-only protocol/UDP-443 behavior is tested separately. It also compares sidecar-bundle and single-document profiles for all three YAML/JSON core targets. This is a focused policy-contract evaluator, not a full native-core traffic simulator.
- Validate first-match rule order and route representative domains/IPs against the final assembled configuration.

## Existing Xray profile review items

- Newer automatic-mode balancer selector/cost/observatory references `us2-`, `usx2-`, and `ush2-` but corresponding outbounds were absent in the reviewed profile.
- UDP/443 blocking appears after domain/IP rules and may not catch traffic matched earlier.
- Legacy broad direct-IP lists remain optional pending scope review.

These are retained as review warnings; the build engine must not silently change policy semantics to hide them.
