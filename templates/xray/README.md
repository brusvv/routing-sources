# Xray templates

These are templates, not standalone configuration files.

- `routing.rules.template.json` — ordered routing rules.
- `routing.settings.template.json` — domain matcher and strategy.
- `dns.template.json` — DNS server configuration.

Replace `__BALANCER_TAG__` with a configured balancer tag. Replace each `@include:path` array item with the full contents of that text list before parsing the result as JSON. The include marker is not native Xray syntax.

Rule order matters. Validate against the exact deployed core version.
