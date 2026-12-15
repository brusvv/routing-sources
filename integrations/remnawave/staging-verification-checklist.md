# Remnawave staging verification checklist

This checklist verifies the generated templates against a real Remnawave Panel. Repository CI does not replace this step: CI validates representative post-injection fixtures but does not execute the Panel backend.

## 1. Prepare an isolated test environment

- [ ] Use a staging Remnawave Panel, not the production panel.
- [ ] Create a dedicated test user and test virtual host/squad assignment.
- [ ] Ensure there is no production subscription URL in shell history, screenshots, issue comments or CI logs.
- [ ] Confirm the Panel supports the selected template mechanism. The Xray JSON template requires Remnawave 2.6.3+.
- [ ] Build the transfer package from the checked-out repository commit:

```bash
routing-sources build-remnawave -o dist/remnawave-package
```

Record the exact Git commit SHA used for the package.

## 2. Upload the four template documents

In the Remnawave Templates section, create one template for each supported response type. Use the exact template display names below; the Response Rule fragment refers to these names.

| Response type | Template name | File to upload |
| --- | --- | --- |
| MIHOMO | `Mihomo Remnawave Foreign Single` | `mihomo/mihomo.yaml` |
| STASH | `Stash Remnawave Foreign Single` | `stash/stash.yaml` |
| SINGBOX | `sing-box Remnawave Foreign Single` | `sing-box/sing-box.json` |
| XRAY_JSON | `Xray Remnawave Foreign Single` | `xray/xray.json` |

- [ ] Verify the Panel saves each template under the intended core, not just under a similarly named client.
- [ ] Re-open each template after saving and confirm the special insertion points have not been removed.
- [ ] Verify the saved template name is an exact, case-sensitive match for the name in the integration table. The backend falls back to `Default` for that response type if the requested name does not exist.
- [ ] Verify each template is saved under the correct core type; names are looked up together with template type.
- [ ] Do not replace the Mihomo/Stash marker lines with empty arrays.
- [ ] Do not replace the sing-box selector `outbounds: null` with an empty list.
- [ ] Do not remove the Xray `remnawave.addVirtualHostAsOutbound` directive before the Panel processes the template.

## 3. Configure Response Rules

Use `response-rules.fragment.json` as a fragment, not as the complete Response Rules configuration.

- [ ] Keep the system Browser rule first.
- [ ] Merge or replace the corresponding Mihomo, Stash and sing-box rules so these custom templates are selected before any broader matching rule.
- [ ] Keep the legacy `CLASH` rule only for clients that actually need the legacy Clash-core response. It is not the Mihomo rule.
- [ ] Keep the system `XRAY_BASE64` fallback.
- [ ] Verify the `subscriptionTemplate` names exactly match the uploaded template names.
- [ ] Do not add a generic `XRAY_JSON` rule without first capturing and verifying the User-Agent of the intended Xray JSON client.
- [ ] If an Xray JSON host has its own per-host template override, set `responseModifications.ignoreHostXrayJsonTemplate: true` on the custom XRAY_JSON rule to force the Routing Sources template.
- [ ] Save the complete ordered Response Rules configuration and re-open it to confirm rule order.

The sample fragment intentionally includes no catch-all rule and does not replace Browser, legacy Clash or Base64 fallback behavior.

## 4. Request each response from the test user's subscription URL

Use the test user's HTTPS subscription URL as a secret. Do not paste it into a public issue or store it in a repo file. For example, read it into an environment variable in a private terminal, then use an observed User-Agent value from the actual client or Panel access logs.

For each test, record only:
- selected response type;
- selected template display name;
- HTTP status and content type;
- whether the panel-generated server/outbound entries are present;
- native-core validation result.

Do not store the full URL or the response body if it contains user-specific credentials.

| Test | Expected response | Required post-injection result |
| --- | --- | --- |
| Mihomo client | MIHOMO / Mihomo Remnawave Foreign Single | Root `proxies` populated; `→ Remnawave` group includes the injected server(s); no marker comment/sentinel remains. |
| Stash client | STASH / Stash Remnawave Foreign Single | Root `proxies` and `→ Remnawave` group populated; final proxy rule points to the selected group. |
| sing-box client | SINGBOX / sing-box Remnawave Foreign Single | Selector `→ Remnawave` has a non-null `outbounds` list; `route.final` references the injected selector tag. |
| Xray JSON client | XRAY_JSON / Xray Remnawave Foreign Single | A `proxy` outbound exists; generated routing rules reference it; the final response does not contain the root `remnawave` directive. |

- [ ] Confirm the Panel returns the expected response type for each actual client User-Agent.
- [ ] Confirm no response accidentally falls through to `XRAY_BASE64` or the legacy `CLASH` response.
- [ ] For an unmatched User-Agent, confirm the normal Base64 fallback still works.
- [ ] Confirm a browser request still selects the Browser subscription page.

## 5. Validate the returned core configs

Copy only redacted configs into a private staging test environment. Keep real server addresses, UUIDs, passwords and subscription links out of Git.

- [ ] Run the pinned Mihomo validator against the returned Mihomo response.
- [ ] Run the pinned sing-box `check` command against the returned sing-box response.
- [ ] Run the pinned Xray `run -test` command against the returned Xray JSON response.
- [ ] Import the Stash response into the exact Stash app version being supported and confirm it parses and shows the injected group.
- [ ] For each client, make one actual route probe for a direct domain, a proxy-selected domain and a rejected domain; verify the result matches the expected routing policy.

A successful native-core config check only verifies parsing. It does not prove that the correct proxy is selected or that traffic reaches the intended server.

## 6. Deeplink checks

Deep links are configured in the Subscription Page installation guide, independently of the routing template.

- [ ] Keep the ordinary HTTPS copy-link and QR fallback available.
- [ ] Test the app-specific URI scheme with the actual installed app.
- [ ] Test URI handlers on systems where multiple clients register `clash://`; do not assume it always opens Clash Verge Rev.
- [ ] Do not use query-based links with raw `{{SUBSCRIPTION_LINK}}` until the encoded-placeholder extension has been released in `@remnawave/subscription-page-types` and deployed in the subscription-page frontend.
- [ ] Do not automatically open an import link on page load. Import must follow a user click.
- [ ] Verify the deep link imports the correct test subscription and that the client fetches the same response type as a direct HTTPS subscription request.

## 7. Record the result

- [ ] Record Panel version, template repository commit SHA, core versions and client versions.
- [ ] Record the selected Response Rule names and response types.
- [ ] Record whether each test passed or failed; do not include subscription URLs, UUIDs or credentials.
- [ ] Update `integrations/remnawave/template-catalog.json` only if a verified contract changes.
- [ ] Do not mark the real Panel integration complete until all four template types have passed this checklist in staging.

## Current status

Repository-side template generation, insertion-point-preservation tests and simulated native-core injection checks pass in CI. A real Remnawave Panel staging run and real client-device deeplink tests have **not** been performed by this repository workflow.
