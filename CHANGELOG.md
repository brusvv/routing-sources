# Changelog

## Unreleased

### Added
- Versioned JSON manifests for routing templates.
- Offline template catalog and `routing-sources list/build` CLI.
- Typed whole-value variables and repository-confined source includes.
- Xray routing rules, settings and DNS manifests.
- Pytest/ruff CI workflow and security-focused builder tests.

### Security
- Reject include path traversal and missing files.
- Reject malformed/nested source include placeholders.
- Reject partial variable interpolation to prevent unsafe text substitution.

### Scope
- First compiler backend is Xray JSON.
- Mihomo, legacy Clash, sing-box, Stash and other target backends are not implemented yet.
