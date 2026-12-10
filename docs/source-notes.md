# Source notes and provenance

## Profiles inspected

- Older: Finland 2, Netherlands, Poland (files supplied 2026-12-05).
- Newer: “Automatic mode” and “Auto-bypass allowlists” (files supplied 2026-12-08).

The newer pair has identical routing lists and DNS lists; only the balancer labels differ. Older profiles contain distinct ad/tracker/domain/IP additions.

## Extracted list inventory

- New block/analytics list: 115 source entries, including repeated entries.
- New proxy-routing list: 35 domains.
- New direct/local list: 77 domains.
- New remote-DNS list: 35 domains.
- New local-DNS list: 84 domains.
- New torrent tracker list: 10 entries.
- Common private/reserved ranges: 17 CIDRs.
- Legacy direct-IP extension: 568 ranges in Netherlands/Poland only.

Lists are retained as source data, not independently verified threat intelligence or a recommendation that all entries should always be routed this way.
