# Xray templates

- `routing.rules.template.json` — ordered routing rules.
- `routing.settings.template.json` — matcher and domain strategy settings.
- `dns.template.json` — DNS servers and routing tags.

Replace `__BALANCER_TAG__` with a configured balancer tag. Expand every `@include:path` marker into the lines from that source file before parsing as JSON. These markers are repository build directives, not native Xray syntax.

Rule order matters. Validate the assembled configuration using the exact core version used by the client.
