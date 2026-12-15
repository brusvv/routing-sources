# Xray templates

These are versioned source fragments, not standalone Xray configurations.

The `foreign-single` template set contains:

- `routing.rules.template.json` — ordered routing rules.
- `routing.settings.template.json` — domain matcher and strategy.
- `dns.template.json` — DNS server configuration.
- `foreign-single/manifest.json` — routing rules template contract.
- `foreign-single/settings.manifest.json` — settings template contract.
- `foreign-single/dns.manifest.json` — DNS template contract.

Build with the offline CLI from the repository root:

```bash
routing-sources build xray-foreign-single --var balancer_tag=foreign
routing-sources build xray-foreign-single-settings
routing-sources build xray-foreign-single-dns
```

Source include paths are repository-relative. Rule order is significant. The output is still a fragment and must be integrated with a complete Xray configuration and checked against the exact runtime version.
