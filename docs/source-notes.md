# Source notes and provenance

## Profiles inspected

- Older: Finland 2, Netherlands, Poland (files supplied 2026-12-05).
- Newer: “Automatic mode” and “Auto-bypass allowlists” (files supplied 2026-12-08).

The two newer profiles have the same 11 routing rules and DNS server lists; balancer labels differ (`auto2` vs `auto`). Older profiles contain additional and differing domain/IP rules.

## Generation policy

- `*-new.txt`: extracted from newer profiles.
- `*-legacy.txt`: extracted from older profiles and kept separately.
- `private-reserved.txt`: 17 common CIDR ranges found across all five profiles.
- `direct-legacy-ru.txt`: additional 568 IP ranges present in older Netherlands/Poland profiles only; intentionally not included in the default rules template.

Duplicate source entries are stored once in the plain-text sets, preserving first-seen order. No classification was independently verified; these are user-supplied source data.
