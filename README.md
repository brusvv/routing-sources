# routing-sources

Reusable routing and DNS source lists for Xray-compatible client configurations.

- `sources/domains/`: domain matchers, one per line; prefixes such as `domain:`, `full:`, and `regexp:` are preserved.
- `sources/ip/`: CIDR ranges, one per line.
- `templates/xray/`: JSON fragments for routing and DNS.
- `docs/`: provenance and validation notes.

The templates contain `@include:` markers and `__BALANCER_TAG__`; expand/substitute them before use. They are fragments, not standalone Xray configurations.

Source lists were extracted from profile files supplied in this conversation on 2026-12-05 and 2026-12-08. They are not independently verified universal blocklists. Review policy, ordering, and outbound tags before deployment.
