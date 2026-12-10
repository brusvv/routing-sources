# Validation checklist

1. Expand `@include:path` markers into JSON arrays. They are build-time placeholders, not native Xray JSON.
2. Substitute `__BALANCER_TAG__` with an existing balancer tag.
3. Confirm all inbound, outbound, and balancer tags exist in the assembled configuration.
4. Confirm DNS inbounds tagged `dns-local`, `dns-remote`, and `dns-core` exist where expected.
5. Check first-match ordering, especially block, torrent, proxy, direct, IP, UDP/443, and catch-all rules.
6. Check overlaps between lists; earlier broad rules can shadow later exceptions.
7. Validate the assembled JSON using the exact Xray/core version deployed.
8. Test representative domain and IP routing using a route inspector.

## Known issues requiring review

- The newer automatic-mode balancer selector/cost/observatory referenced `us2-`, `usx2-`, and `ush2-` although matching outbounds were absent from the reviewed profile.
- UDP/443 block is after domain/IP rules and therefore may not catch traffic matched earlier.
- The legacy broad direct-IP list remains optional until its intended scope is confirmed.
