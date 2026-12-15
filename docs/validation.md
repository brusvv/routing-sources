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
11. Keep build generation offline and read-only with respect to source files.

## Target-native validation

Repository-level validation is not a replacement for target-core validation.

- Xray: validate the fully assembled config or fragment with the exact deployed Xray version and its surrounding inbounds/outbounds/balancers.
- Mihomo: use the exact Mihomo binary/config schema version.
- sing-box: use the exact sing-box version and `check` command; validate local source-format rule-set files and action-based route rules against that version.
- Stash: validate with its own documented schema/runtime or a pinned fixture. Remnawave `CLASH` is mapped to the same Mihomo target in this project; validate the output against the supported Mihomo core version and the capabilities of each intended client application.
- Validate first-match rule order and route representative domains/IPs against the final assembled configuration.

## Existing Xray profile review items

- Newer automatic-mode balancer selector/cost/observatory references `us2-`, `usx2-`, and `ush2-` but corresponding outbounds were absent in the reviewed profile.
- UDP/443 blocking appears after domain/IP rules and may not catch traffic matched earlier.
- Legacy broad direct-IP lists remain optional pending scope review.

These are retained as review warnings; the build engine must not silently change policy semantics to hide them.
