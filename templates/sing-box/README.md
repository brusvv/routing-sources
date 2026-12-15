# sing-box templates

sing-box uses its own JSON schema and route action model. These templates are not converted Mihomo YAML and do not assume legacy Clash semantics.

The initial foreign-single route fragment uses action: route and outbound fields, plus a required proxy_name variable. Its reject rules require sing-box 1.13.0 or newer, where the route reject action is available. The supplied outbound must already exist in the consuming configuration.

Build: routing-sources build sing-box-foreign-single --var proxy_name=proxy

This output is a route fragment, not a complete sing-box configuration. Validate it with the exact sing-box version used by the consumer before deployment.
