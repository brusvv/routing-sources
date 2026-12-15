# Mihomo templates

Mihomo has a native YAML backend. Do not treat this output as legacy Clash YAML or sing-box JSON.

The initial foreign-single artifact is a configuration fragment intended to be merged with a user's complete Mihomo config. Its rule-provider names are stable integration points; matching provider payloads are emitted as separate artifacts in the next implementation step.

Build:

```bash
routing-sources build mihomo-foreign-single
```

The current template intentionally keeps the proxy group minimal. A consumer must supply actual proxy names/nodes and review rule order before deployment.
