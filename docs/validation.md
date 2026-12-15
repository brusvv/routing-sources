# Validation contract

## Repository-level validation

1. Load and validate every template manifest.
2. Reject duplicate template IDs and unsupported manifest/variable types.
3. Resolve templates and source includes from the repository root only.
4. Reject missing files, path traversal and unresolved placeholders.
5. Preserve source line ordering and duplicates in v0.1.
6. Validate required JSON paths and required tags declared by the manifest.
7. Emit deterministic JSON with stable formatting.
8. Keep build generation offline and read-only with respect to source files.

## Target-native validation

Repository-level validation is not a replacement for target-core validation.

- Xray: validate the fully assembled config or fragment with the exact deployed Xray version and its surrounding inbounds/outbounds/balancers.
- Mihomo: use the exact Mihomo binary/config schema version.
- sing-box: use the exact sing-box version and `check` command.
- Stash / Clash / app-specific dialects: validate with their own documented schema/runtime or a pinned fixture.
- Validate first-match rule order and route representative domains/IPs against the final assembled configuration.

## Existing Xray profile review items

- Newer automatic-mode balancer selector/cost/observatory references `us2-`, `usx2-`, and `ush2-` but corresponding outbounds were absent in the reviewed profile.
- UDP/443 blocking appears after domain/IP rules and may not catch traffic matched earlier.
- Legacy broad direct-IP lists remain optional pending scope review.

These are retained as review warnings; the build engine must not silently change policy semantics to hide them.
