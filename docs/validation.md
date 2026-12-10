# Validation checklist

1. Expand `@include:path` markers into JSON arrays; they are repository build placeholders, not native Xray JSON syntax.
2. Substitute `__BALANCER_TAG__` with an existing balancer tag.
3. Confirm all inbound, outbound, and balancer tags exist.
4. Ensure DNS inbounds for `dns-local`, `dns-remote`, and `dns-core` exist if those routing rules are expected to match.
5. Check first-match ordering, especially block, torrent, proxy, direct, IP, UDP/443, and catch-all.
6. Check overlaps between lists; earlier broad rules may shadow later exceptions.
7. Validate assembled JSON against the exact deployed Xray/core version.
8. Test representative domains and IPs with route inspection.

## Known review items

- Newer automatic-mode balancer selector/cost/observatory references `us2-`, `usx2-`, and `ush2-` but corresponding outbounds were absent in the reviewed profile.
- UDP/443 blocking appears after domain/IP rules and may not catch traffic matched earlier.
- Legacy broad direct-IP lists remain optional pending scope review.
