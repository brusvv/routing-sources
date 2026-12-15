# Remnawave-native template integration

## Purpose

The profiles in this folder are different from standalone client configs. They preserve the insertion points used by Remnawave while compiling the repository's routing sources into a **single subscription template document**.

Remnawave supports multiple templates per core (since Panel 2.2.0), and Response Rules can select a named template with `responseModifications.subscriptionTemplate`. Response Rules are evaluated in order; the first matching rule wins. Use the template profile together with the corresponding response-rule fragment in this directory.

Official references:

- [Remnawave Templates](https://docs.rw/learn-en/templates/)
- [Remnawave Response Rules](https://docs.rw/learn-en/routing-rules/)
- [Mihomo Remnawave-specific template keys](https://docs.rw/guides/templates/mihomo/)
- [Xray JSON Remnawave injection directives](https://docs.rw/learn/xray-json-advanced/)
- [Backend Response Rule modification schema](https://github.com/remnawave/backend/blob/main/libs/contract/models/response-rules/response-rule-modifications.schema.ts)
- [Backend template lookup and fallback](https://github.com/remnawave/backend/blob/main/src/modules/subscription-template/repositories/subscription-template.repository.ts)
- [Backend Xray JSON per-host rendering](https://github.com/remnawave/backend/blob/main/src/modules/subscription-template/generators/xray-json.generator.service.ts)


## Build the Remnawave template documents

The recommended way is to create a complete transfer package in one command:

```bash
routing-sources build-remnawave -o dist/remnawave-package
```

It contains:

- four core-native template documents, each in its own folder;
- `response-rules.fragment.json`;
- `template-catalog.json`;
- `deeplink-registry.json`;
- this integration guide as `README.md`.

It never contains a user's short UUID or a rendered subscription URL. Upload the four template documents to the matching core tabs and merge the Response Rule fragment into the panel's ordered rules. The package also includes [STAGING-CHECKLIST.md](staging-verification-checklist.md) for the actual Panel verification step.

You can also build one template profile at a time. Run from the root of this repository:

```bash
routing-sources build-profile mihomo-remnawave-foreign-single \
  -o dist/remnawave/mihomo

routing-sources build-profile stash-remnawave-foreign-single \
  --var proxy_group="→ Remnawave" \
  -o dist/remnawave/stash

routing-sources build-profile sing-box-remnawave-foreign-single \
  --var proxy_name="→ Remnawave" \
  -o dist/remnawave/sing-box

routing-sources build-profile xray-remnawave-foreign-single \
  -o dist/remnawave/xray
```

Upload the generated document from each directory to the corresponding Remnawave Templates core:

| Profile | Remnawave core/template type | Response type | Generated file |
| --- | --- | --- | --- |
| `mihomo-remnawave-foreign-single` | Mihomo | `MIHOMO` | `mihomo.yaml` |
| `stash-remnawave-foreign-single` | Stash | `STASH` | `stash.yaml` |
| `sing-box-remnawave-foreign-single` | Sing-box | `SINGBOX` | `sing-box.json` |
| `xray-remnawave-foreign-single` | Xray JSON | `XRAY_JSON` | `xray.json` |

The repository's `single-document` delivery mode means one template document per client response. It does **not** mean the template contains all the runtime server details; Remnawave injects those details at its documented insertion points.

### Template names are exact and fallback is silent

The backend looks up the selected subscription template using the exact `name` **and** `templateType`. If no matching template is found, it silently selects the template named `Default` for that response type. A typo, different capitalization, or template saved under the wrong core can therefore return a valid but unintended default config rather than an obvious error.

- Create the template under the matching core type.
- Use the exact display name from the table above.
- After saving, re-open the template list and verify the saved name and core type.
- The package's template catalog and tests check the names referenced by the Response Rule fragment.



## Panel insertion points — do not remove

### Mihomo

The generated YAML preserves these exact markers:

```yaml
proxies: # LEAVE THIS LINE!
proxy-groups:
  - name: "→ Remnawave"
    type: select
    proxies: # LEAVE THIS LINE!
```

The panel populates the root `proxies` list and the group's `proxies` list. The YAML serializer in this repository has an explicit round-trip test to ensure these comment markers survive source expansion.

Mihomo routing data is compiled into inline classical rule providers; there are no external sidecar files.

### Stash

The generated YAML preserves the same two insertion points used by the Remnawave Stash template convention:

```yaml
proxies: # LEAVE THIS LINE!
proxy-groups:
  - name: "→ Remnawave"
    type: select
    proxies: # LEAVE THIS LINE!
```

Domain and IP sources are expanded into ordinary Stash rules with explicit `DIRECT`, `REJECT` or `→ Remnawave` actions. The profile does not use a `type: inline` classical provider.

### Sing-box

The generated JSON includes the selector outbound placeholder:

```json
{
  "tag": "→ Remnawave",
  "type": "selector",
  "outbounds": null,
  "interrupt_exist_connections": true
}
```

The `null` outbound list is intentional: it follows the current Remnawave sing-box subscription template. Do not replace it with an empty list before the panel processes the template. The same tag is used by `route.final` and the generated proxy route rules.

### Xray JSON

The Xray JSON generator renders the template once per resolved host and returns a JSON array of per-host configuration objects. Each host's config gets its own generated `proxy` outbound from `addVirtualHostAsOutbound`; this is the expected `XRAY_JSON` subscription format, not a single standalone JSON object.

A host may also have its own Xray JSON template in its client overrides. By default, that host template takes precedence over the template selected by the Response Rule. To force the named Routing Sources template, a custom `XRAY_JSON` Response Rule must include:

```json
{
  "responseType": "XRAY_JSON",
  "responseModifications": {
    "subscriptionTemplate": "Xray Remnawave Foreign Single",
    "ignoreHostXrayJsonTemplate": true
  }
}
```

This repository deliberately does not include that rule in the generic fragment because there is no verified universal User-Agent pattern for every Xray JSON client. Add an earlier rule only after identifying the exact client User-Agent and validating the client against the returned JSON array. Do not copy the snippet as an unconditional rule.

The generated template includes:

```json
{
  "remnawave": {
    "addVirtualHostAsOutbound": true
  }
}
```

Remnawave removes this directive from the final client JSON and adds the virtual host as an outbound tagged `proxy`. Routing rules therefore use `outboundTag: "proxy"`. The documented directive requires **Remnawave 2.6.3 or newer**.

The generated template includes only static `direct` and `block` outbounds; the panel supplies the `proxy` outbound from the assigned virtual host.

## Select the custom templates with Response Rules

The example fragment is [response-rules-foreign-single.fragment.json](response-rules-foreign-single.fragment.json). It assigns the custom template names while keeping the existing core response types.

Important:

1. These are **fragment rules**, not a replacement for the complete default Response Rules file.
2. Replace the corresponding default Mihomo, Stash and sing-box rules, or place the custom rules before them. Do not append them below rules that already match the same User-Agent.
3. Keep the Browser rule first and preserve the Base64 fallback.
4. Keep or separately handle the legacy `CLASH` rule. This repository does not implement the legacy Clash response format.
5. The response type and deep-link scheme are separate. A link such as `clash://` only opens an app; it does not select `CLASH` versus `MIHOMO`.
6. A typo or missing template name silently falls back to `Default` for that response type. Verify the exact name and core type in the Panel.
7. For Xray JSON, the host-specific Xray JSON template overrides the Response Rule template unless `ignoreHostXrayJsonTemplate: true` is set.

The default core mapping remains:

| User-Agent family | Response type | Template selected by the fragment |
| --- | --- | --- |
| Mihomo / modern Clash-family clients | `MIHOMO` | Mihomo Remnawave Foreign Single |
| Stash | `STASH` | Stash Remnawave Foreign Single |
| SFA, Karing, sing-box | `SINGBOX` | sing-box Remnawave Foreign Single |
| Legacy Clash core | `CLASH` | Not provided here |
| Unmatched clients | `XRAY_BASE64` | Keep the default fallback |

Do not add Happ, Hiddify or v2rayNG to an `XRAY_JSON` rule just because this repository has an Xray JSON profile. Their exact response format must be chosen deliberately and tested with the app.

## Deeplink relationship

The deep link belongs in the Subscription Page installation guide. After it opens, the app requests the normal HTTPS subscription URL. Remnawave still chooses the response type and template through User-Agent / Response Rules.

The [deeplink registry](deeplink-registry.json) records the app URI schemes, encoding requirements and observed default response rule. The current Subscription Page TemplateEngine lacks encoded placeholders for query-based links; see [the encoded-placeholder upstream proposal](subscription-page-template-engine-extension.md).

## Validation boundary

CI builds all four Remnawave-native templates. For Xray, Mihomo and sing-box, CI then substitutes local dummy server entries at the documented panel insertion points and validates the resulting config with pinned native core versions.

These checks prove the rendered core-native config is accepted after a representative injection. They do **not** emulate the Remnawave Panel backend itself. Stash is covered by YAML and structural tests because no portable Linux native config-check CLI is documented.

Before production rollout, test a real subscription on a test user/virtual host in a staging Remnawave panel. In particular, verify the generated `proxy` / `→ Remnawave` entry exists and that every selected app receives the intended Response Rule.
