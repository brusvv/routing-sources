# routing-sources

Reusable routing sources and deterministic rule-template builds for multiple client and proxy engines.

## Repository layout

- `sources/domains/`: domain matchers, one per line; Xray prefixes such as `domain:`, `full:` and `regexp:` are preserved as source data.
- `sources/ip/`: CIDR ranges, one per line.
- `templates/<target>/`: versioned target-specific templates and manifests.
- `src/routing_sources/`: offline template catalog and build CLI.
- `docs/`: source provenance, validation, template-engine contract and [client/target compatibility matrix](docs/client-target-matrix.md). [Deeplink research](docs/deeplinks.md) and [Remnawave-native template integration](integrations/remnawave/remnawave-integration.md) document subscription-page and panel integration separately from core config compilation.
- `tests/`: isolated build and security tests.

## Quick start

Python 3.10+:

```bash
python -m pip install -e ".[dev]"
routing-sources list
routing-sources build xray-foreign-single --var balancer_tag=foreign
routing-sources build xray-foreign-single-settings
routing-sources build xray-foreign-single-dns
routing-sources build mihomo-foreign-single --var proxy_name=EXISTING_PROXY
routing-sources build sing-box-foreign-single --var proxy_name=proxy
routing-sources profiles
routing-sources deeplinks
routing-sources deeplinks --platform android
routing-sources build-profile xray-foreign-single --var balancer_tag=foreign -o dist/bundles/xray
routing-sources build-profile mihomo-foreign-single --var proxy_name=EXISTING_PROXY -o dist/bundles/mihomo
routing-sources build-profile mihomo-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/mihomo-inline
routing-sources build-profile sing-box-foreign-single --var proxy_name=proxy -o dist/bundles/sing-box
routing-sources build-profile sing-box-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/sing-box-inline
routing-sources build-profile stash-foreign-single --var proxy_name=EXISTING_PROXY -o dist/bundles/stash
routing-sources build-profile stash-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/stash-inline
routing-sources build-profile mihomo-remnawave-foreign-single -o dist/remnawave/mihomo
routing-sources build-profile stash-remnawave-foreign-single --var proxy_group="→ Remnawave" -o dist/remnawave/stash
routing-sources build-profile sing-box-remnawave-foreign-single --var proxy_name="→ Remnawave" -o dist/remnawave/sing-box
routing-sources build-profile xray-remnawave-foreign-single -o dist/remnawave/xray
routing-sources build-remnawave -o dist/remnawave-package
pytest
```

Use `-o path/to/file.json` to write one rendered artifact. For a complete client bundle, use `routing-sources profiles` and `routing-sources build-profile <profile-id> -o <directory>`; the profile command renders the config fragment and all referenced local rule files together. Builds are offline and never deploy or modify a live proxy.

## Remnawave subscription templates

Build the four panel-native templates, their Response Rule fragment, machine-readable template catalog and deeplink registry into one transfer folder:

```bash
routing-sources build-remnawave -o dist/remnawave-package
```

See [Remnawave integration instructions](integrations/remnawave/remnawave-integration.md) before uploading the templates. The generated package does not configure a live panel or change Response Rules. It also includes a [staging verification checklist](integrations/remnawave/staging-verification-checklist.md); repository CI does not claim that a real Panel test has been performed.

## Template engine v0.1

Each template has a versioned `manifest.json` that declares its target, output, source template, typed variables and validation requirements. `@include:path/to/list.txt` expands a source list. A complete JSON string value `${variable_name}` is replaced with a type-checked JSON value; arbitrary string interpolation is intentionally not supported.

The current backends are Xray JSON, Mihomo YAML, Stash YAML and current sing-box JSON. Modern Clash-branded apps that use Mihomo are served through Remnawave's `MIHOMO` response type; the separate legacy `CLASH` response type is out of scope. Mihomo (`inline-rule-providers`), Stash (`inline-rules`) and sing-box (`inline-route-rules`) each provide a self-contained single-document preset as well as a local sidecar bundle for manual deployment. Client application names remain free-form profile metadata; the project does not hardcode a client list. Legacy sing-box response formats are out of scope.

## Important

- Modern Clash-branded clients using the Mihomo core should receive the Remnawave `MIHOMO` response type. The separate legacy `CLASH` response format is not implemented.
- Source lists are not universal threat-intelligence feeds. Review provenance, duplicates, overlaps and policy order.
- A successful build validates repository-level structure, not compatibility with every deployed core version. Run a version-pinned native validator and representative route tests before deployment.
- Consumers should pin this repository to an immutable commit or release. Do not fetch a moving branch in production.
