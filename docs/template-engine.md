# Versioned routing template engine

## Purpose

This repository is the independent source and template project. It owns reusable rule lists, manifests, target templates and deterministic build artifacts. It does not own Remnawave API calls, live server deployment, client detection or the server-deployment UI.

## Concepts

- **Source:** a maintained text file containing domains or CIDRs.
- **Template:** a target-format document with controlled include and variable placeholders.
- **Manifest:** versioned metadata describing the template, its target, output, variables and validation requirements.
- **Build:** deterministic expansion of sources and typed variables into a target artifact.
- **Consumer:** another project (such as server-deployment) that pins this repository to a commit and consumes built artifacts.
- **Build profile:** a validated manifest that groups several templates into one coherent client bundle, maps variables to the artifacts that need them and assigns safe relative output paths.
- **Remnawave response types and client agents:** optional profile metadata. A profile may declare the response type it can serve as one document; client-agent labels are free-form names and do not affect serialization or User-Agent regexes. Legacy `CLASH` is not an alias for `MIHOMO`.

## Manifest contract (v1)

Manifests are JSON. Templates and outputs may be JSON or YAML; YAML uses PyYAML safe loading/dumping.

Required fields: `id`, `version`, `name`, `target`, `template`, `output`.

Optional fields: `description`, `output_type`, `variables`, `required_paths`, `required_tags`.

A variable has a stable name, type, required/default semantics, source classification and description. Supported types: string, integer, number, boolean. Supported output formats: `json`, `yaml`. User-provided values are never interpolated into raw JSON text: the renderer replaces an entire JSON string token of the form `${variable_name}` with a correctly typed JSON value. This avoids quoting/injection errors.

Source includes use `@include:relative/path.txt` as a complete string item and are permitted only inside arrays. Optional typed transforms use `@include:relative/path.txt|transform-name`. Includes resolve relative to the repository root; path traversal and missing files are rejected. Comments and empty lines are skipped; order and duplicate entries are preserved intentionally in v1. Nested includes and variable placeholders inside source lists are rejected. Mihomo inline transforms can attach a route policy, while `mihomo-classical-domain` and `mihomo-classical-ip` emit policy-free entries for local `rule-providers` (YAML `payload`, `behavior: classical`, `type: file`). Stash has separate `stash-classical-domain` and `stash-classical-ip` transforms and emits its own local provider contract (`behavior`, `format`, `path`, with no Mihomo `type: file`). sing-box inline transforms can attach route actions; `singbox-source-domain` and `singbox-source-ip` instead emit actionless Headless Rules inside versioned local source-format rule-sets. Mihomo, Stash and sing-box profiles reference five independent files (ads, BitTorrent trackers, proxy-selected domains, direct-local domains and private/reserved IP ranges), keeping match data separate from route actions. All target transforms now parse through a typed source-rule intermediate representation: matcher kind, original value, source path and 1-based line number (plus a normalized CIDR form where applicable). Xray serializes the typed records back to its source-list spelling; Mihomo, Stash and sing-box map the same records to their native matcher fields. This keeps parsing and provenance common while leaving target policy and output schemas separate.

## Build and validate

Install for development:

```bash
python -m pip install -e ".[dev]"
pytest
```

List templates:

```bash
routing-sources list
```

Build one template:

```bash
routing-sources build xray-foreign-single --var balancer_tag=foreign
```

Feature presets keep the target dialect stable while changing how rule data is packaged. Mihomo currently provides two profiles for the `MIHOMO` response target:

- `local-rule-providers`: six-file bundle (`config.yaml` plus five provider payloads). Use when the consumer can read the referenced local files.
- `inline-rules`: one self-contained `config.yaml`, with all domain and CIDR entries expanded directly into `rules`. Use when the consumer receives only a single configuration document and cannot load sidecar files.

Both presets compile the same sources and must produce the same route decisions. Assign operator-defined `client_agents` names to the profile matching the capabilities of the actual app/version; the project does not assume that every app with “Clash” in its name has identical sidecar-file support.

### Remnawave-native templates

For Remnawave panel deployment, use the separate remnawave-specific profiles rather than the standalone configs. They preserve the panel's special injection points:

- Mihomo and Stash YAML comments LEAVE THIS LINE are preserved during YAML parse/render.
- sing-box keeps the selector's outbounds: null injection point.
- Xray JSON uses the root remnawave.addVirtualHostAsOutbound directive (Remnawave 2.6.3+).

The output remains one subscription template document. The panel adds user-specific proxies/outbounds when it renders a subscription. Custom named templates are selected through the ordered Response Rules responseModifications.subscriptionTemplate field; the core response type must still match the app. See the Remnawave-native integration guide.

Profiles declare a `delivery_mode`:

- `single-document`: exactly one generated configuration document. Suitable for a Remnawave subscription response body, subject to the target template's expected placeholders and surrounding settings.
- `sidecar-bundle`: a primary config plus external provider/rule-set files. The consumer must materialize the extra files at the configured paths; Remnawave does not turn several build artifacts into one subscription response automatically.
- `multi-component`: several fragments that a downstream integrator must merge/assemble before using them as one native configuration.

For Remnawave subscription responses, prefer the self-contained profiles: Mihomo `inline-rule-providers`, Stash `inline-rules`, and sing-box `inline-route-rules`. Sidecar bundles remain useful for manual filesystem deployments or a separately hosted remote-provider design.

List and build complete client bundles:

```bash
routing-sources profiles
routing-sources build-profile mihomo-foreign-single --var proxy_name=EXISTING_PROXY -o dist/bundles/mihomo
routing-sources build-profile mihomo-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/mihomo-inline
routing-sources build-profile sing-box-foreign-single --var proxy_name=proxy -o dist/bundles/sing-box
routing-sources build-profile sing-box-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/sing-box-inline
routing-sources build-profile stash-foreign-single --var proxy_name=EXISTING_PROXY -o dist/bundles/stash
routing-sources build-profile stash-foreign-single-inline --var proxy_name=EXISTING_PROXY -o dist/bundles/stash-inline
```

A profile validates template references, target compatibility, required variable mappings and unique safe artifact paths before rendering. All artifacts are rendered before the CLI writes the bundle. Variables are passed only to the templates that declare them. Optional `remnawave_response_types` records the Remnawave response labels served by a single-document profile; optional `client_agents` records arbitrary app/agent names for downstream display. Client names are not interpreted as User-Agent regular expressions. The legacy `CLASH` response type is not an alias for `MIHOMO` and is out of scope; modern Clash-branded apps that use Mihomo should be routed to `MIHOMO` by Remnawave Response Rules. Only the current `SINGBOX` response type is in scope; legacy sing-box subscription formats are intentionally excluded.

For example, the single-document Mihomo profile declares its current Remnawave response type while leaving the app names operator-defined:

```json
{
  "target": "mihomo",
  "remnawave_response_types": ["MIHOMO"],
  "client_agents": ["My desktop client", "My Android client"]
}
```

Add or rename entries in `client_agents` as needed. This metadata does not change the generated YAML or configure Remnawave's User-Agent matching rules.

Write artifacts to stdout by default or use `-o path/to/output.json`.

CI runs lint, unit tests, deterministic bundle builds, cross-target routing-policy fixtures and pinned native validation for Xray, Mihomo and current sing-box. Validator versions and SHA-256 hashes are recorded in `ci/native-cores.json`. Stash YAML/rule-provider structure is covered by repository tests because the official Stash docs do not document a portable Linux config-check CLI. Generated `dist/` artifacts and downloaded `.native/` binaries are build outputs and should not be committed.

## Safety and scope

- Builds are offline and deterministic; no network access occurs during compilation.
- Includes are confined to the repository root.
- A template does not deploy itself.
- A successful JSON/YAML build is not proof that the deployed client/core version accepts the configuration. Consumers still run version-pinned native validation and runtime route probes.
- Existing source lists are not universal threat intelligence. Review provenance, duplicates, overlaps and rule order.
