# Remnawave client deep links

## Finding

Deep links are feasible, but they belong to the **Remnawave subscription page / installation guide**, not to the generated Xray, Mihomo, sing-box or Stash configuration.

The subscription page already supports buttons with type **subscriptionLink**. The current frontend:

1. constructs the user’s normal subscription URL from the current subscription-page URL and the user’s short UUID;
2. runs the button link through **TemplateEngine.formatWithMetaInfo**;
3. opens the result with **window.open(..., "_blank")**.

The current formatter substitutes **{{SUBSCRIPTION_LINK}}**, **{{USERNAME}}** and the existing HAPP/INCY encrypted-link placeholders. It substitutes strings as-is; it does **not** percent-encode the subscription URL or username. The current URL constructor also clears the page URL’s query, hash and auth before adding the user’s short UUID.

Sources:

- [Remnawave default subscription-page config](https://github.com/remnawave/templates/blob/main/remnawave-default/subscription-page/subscription-page-default-config.json)
- [Remnawave subscription-page installation guide connector](https://github.com/remnawave/subscription-page/blob/main/frontend/src/widgets/main/installation-guide/installation-guide.connector.tsx)
- [Remnawave subscription-page TemplateEngine](https://github.com/remnawave/subscription-page/blob/main/frontend/src/shared/utils/template-engine.ts)
- [Remnawave subscription URL constructor](https://github.com/remnawave/subscription-page/blob/main/frontend/src/shared/utils/construct-subscription-url/construct-subscription-url.tsx)
- [Remnawave template/response-format model](https://docs.rw/learn-en/templates/)

## Confirmed client schemes

The registry lives in [integrations/remnawave/deeplink-registry.json](../integrations/remnawave/deeplink-registry.json). It separates the URI scheme, target core, response type, URL location and encoding requirements. The registry does not assume that a client name determines the Remnawave response format.

Inspect the curated registry from the repository CLI:

```bash
routing-sources deeplinks
routing-sources deeplinks --platform android
routing-sources deeplinks --status requires-encoded-placeholder
routing-sources deeplinks --platform android --json
```

This command prints URI templates with placeholders only. It never constructs a user's subscription URL or embeds a short UUID.

| Client | URI template | Target / response | Default Response Rule | Current page formatter |
| --- | --- | --- | --- | --- |
| Happ | **happ://add/{{SUBSCRIPTION_LINK}}** | Client-managed | Fallback Base64 | Ready: raw path placeholder |
| Hiddify | **hiddify://import/{{SUBSCRIPTION_LINK}}** | sing-box-based app / **XRAY_BASE64** by current fallback | Fallback Base64 | Ready: raw path-style sublink; present in Remnawave's VPN4TV Android TV block |
| Hiddify | **hiddify://import/{{SUBSCRIPTION_LINK}}** | sing-box app / **XRAY_BASE64** by current fallback | Fallback Base64 | Ready: raw path-style sublink |
| Prizrak-Box | **prizrak-box://install-config?url={{SUBSCRIPTION_LINK}}** | Mihomo / **MIHOMO** | Mihomo Clients | Ready for documented plain HTTPS URL shape |
| Stash | **stash://install-config?url={{SUBSCRIPTION_LINK_ENCODED}}** | Stash / **STASH** | Stash (iOS, macOS) | Requires encoded placeholder |
| Clash Verge Rev | **clash://install-config?url={{SUBSCRIPTION_LINK_ENCODED}}** | Mihomo / **MIHOMO** | Mihomo Clients | Requires encoded placeholder |
| Karing | **karing://install-config?url={{SUBSCRIPTION_LINK_ENCODED}}&name=Remnawave** | sing-box / **SINGBOX** by current default rule | Sing-box clients | Requires encoded placeholder |
| sing-box for Android (SFA) | **sing-box://import-remote-profile?url={{SUBSCRIPTION_LINK_ENCODED}}#Remnawave** | sing-box / **SINGBOX** | Sing-box clients | Requires encoded placeholder |
| FlClashX | **flclashx://install-config?url={{SUBSCRIPTION_LINK_ENCODED}}** | Mihomo / **MIHOMO** | Mihomo Clients | Requires encoded placeholder |
| v2rayNG | **v2rayng://install-config/?url={{SUBSCRIPTION_LINK_ENCODED}}** | Xray-family / **XRAY_BASE64** by current fallback | Fallback Base64 | Requires encoded placeholder |

### Why encoding matters

For schemes that place a subscription URL in a query parameter, the target URL should be encoded as **one query value**. Otherwise **?**, **&**, **#** or percent-escapes inside the subscription URL can be interpreted as part of the outer deep link.

Karing's upstream README lists Windows 10+, Android 8+, Linux, iOS 15+, macOS 12+ and tvOS 17+. These are app support floors; the deeplink scheme still depends on system scheme registration and app settings.

The requirement is explicit in the upstream docs/code:

- Stash documents **stash://install-config?url=url-encoded** (and the **clash://** alias).
- Clash Verge Rev documents **clash://install-config?url=URI-encoded-url**.
- Karing says URL-scheme parameters must be URL-encoded.
- sing-box’s graphical-client contract is **sing-box://import-remote-profile?url=urlEncodedURL#urlEncodedName**; SFA registers the **sing-box://import-remote-profile** Android intent and parses that URI.
- FlClashX documents **flclashx://install-config?url=URL-encoded subscription link**.
- v2rayNG registers **v2rayng://install-config** and reads the **url** query parameter; its import handler URL-decodes the extracted value.

The registry therefore uses **{{SUBSCRIPTION_LINK_ENCODED}}** for query-value schemes. This is a **proposed new Remnawave TemplateEngine placeholder**, not a currently supported placeholder.

## Small upstream change required

Add two lazy values in Remnawave’s **TemplateEngine.formatWithMetaInfo**:

    USERNAME_ENCODED: () => encodeURIComponent(metaInfo.username),
    SUBSCRIPTION_LINK_ENCODED: () => encodeURIComponent(metaInfo.subscriptionUrl),

This keeps the existing raw placeholders backward-compatible while allowing URI templates to comply with client encoding requirements. No client-specific encoding logic should be duplicated in the routing templates.

There are two upstream repositories involved in this small change:

1. In **remnawave/backend**, add `USERNAME_ENCODED` and `SUBSCRIPTION_LINK_ENCODED` to `SUBSCRIPTION_PAGE_TEMPLATE_KEYS` in `libs/subscription-page/constants/template-keys.constant.ts`. The exported `TSubscriptionPageTemplateKey` is derived from this array.
2. Publish the updated `@remnawave/subscription-page-types` package, then bump the dependency in **remnawave/subscription-page** and add the two lazy values above in `frontend/src/shared/utils/template-engine.ts`.

The subscription-page repo currently declares `@remnawave/subscription-page-types@0.5.1`; do not assume the new keys exist in that published version. The current backend source is the source of the type union, not the subscription-page repository itself.

The proposed source changes are recorded in [the upstream integration patch note](../integrations/remnawave/subscription-page-template-engine-extension.md). This repository does not modify either upstream project.

After that extension, query-based buttons can safely use the registry’s encoded examples. Path-based Happ import can keep the currently supported raw **{{SUBSCRIPTION_LINK}}** form.

## Shared `clash://` scheme

The `clash://` URI scheme is not unique to Clash Verge Rev. Stash documents it as an alias for its own `stash://` actions; Karing listens for both `karing://` and `clash://`; FlClashX accepts `clash://` as an alias for its own `flclashx://` import route. When several of these apps are installed, the operating system's handler registration determines which app opens. Do not use the generic `clash://` link when a client-specific scheme is available. For Stash, Karing and FlClashX, prefer `stash://`, `karing://` and `flclashx://`, respectively. Clash Verge Rev currently documents the shared `clash://` form, so test actual handler resolution on a device with the intended app set.

## Important distinction: URL scheme vs response type

**clash://** is a URI scheme registered by apps such as Clash Verge Rev, Karing and Stash. It does **not** mean that Remnawave should return the legacy **CLASH** format.

Clash Verge Rev uses the Mihomo core. Modern Clash-branded apps that consume Mihomo YAML should be routed to Remnawave’s **MIHOMO** response type. The separate **CLASH** response type remains out of scope here.

The deep link only opens the app’s import flow. The app then fetches the ordinary HTTPS subscription URL; Remnawave still selects the response format using the request’s client identity / Response Rules. A deep link does not package sidecar files and does not change **delivery_mode**.

## What Remnawave sends after import

The URI scheme does not select the body format. The app opens the ordinary HTTPS subscription URL, then the current default Response Rules select a response type by their ordered User-Agent conditions:

| Default rule order | User-Agent condition | Response type | Deeplink clients affected |
| --- | --- | --- | --- |
| 1 | Browser `Accept: text/html` | `BROWSER` | Browser page, not an app import |
| 2 | Mihomo/Clash-family regex (`flclash`, `mihomo`, `prizrak-box`, `clash-verge`, etc.) | `MIHOMO` | Clash Verge Rev, FlClashX, Prizrak-Box |
| 3 | `^stash` | `STASH` | Stash |
| 4 | `^sfa|sfi|sfm|sft|karing|singbox` | `SINGBOX` | SFA, Karing |
| 5 | `^clash` | `CLASH` | Only legacy Clash-core clients not already captured by rule 2 |
| 6 | Catch-all | `XRAY_BASE64` | Happ and v2rayNG under the current default rules, unless an earlier custom rule matches |

The order matters: a modern Clash Verge Rev User-Agent matches the Mihomo rule before the broad legacy `^clash` rule. The fact that its deep-link scheme is `clash://` does not mean it should receive response type `CLASH`.

Two caveats for this repository:

- Happ and v2rayNG currently fall through to `XRAY_BASE64` in the upstream default Response Rules; this repository's Xray target generates `XRAY_JSON` fragments, not Base64 share-link output. To use the Xray JSON artifacts, the operator must deliberately configure a compatible earlier response rule and verify the resulting payload in the actual client. Hiddify also falls through to `XRAY_BASE64` by default; its official docs say the app can import Xray/V2Ray-style share-link subscriptions, but this repository does not generate that Base64 payload. The current Remnawave default subscription-page config includes the Hiddify URI in its `vpn4tv` Android TV guide block; the app itself has broader platform support.
- Response-rule behavior can be customized in Remnawave. The table describes the upstream default snapshot, not an immutable requirement. The deeplink registry records the observed default rule per client and the source snapshot used for review.

Source: [Remnawave default response rules](https://github.com/remnawave/templates/blob/main/remnawave-default/response-rules/srr-default-config.json).


## Safety and UX

- Treat the subscription URL as a bearer credential. A deep link contains it; never log it, commit a rendered link, paste it into public issue text or expose it in analytics.
- Keep the action user-initiated. Do not auto-open a deep link on page load.
- Do not use connection-control actions such as **connect**, **start** or **toggle** as subscription buttons. This registry is limited to profile import.
- Some clients may import or activate a profile without a second confirmation. FlClashX documentation explicitly says its install-config link adds the profile immediately; test the UX and warning behavior on the exact client version.
- Treat platform registration as app/version dependent. A registered scheme can fail if the app is absent, another app has claimed the scheme, or OS registration is broken. In particular, `clash://` is shared by several clients; its handler is not guaranteed to be Clash Verge Rev.
- Keep a visible copy-subscription-link fallback for every app-specific deep link.
- Do not assume a deeplink response format from the URI scheme name. Configure Remnawave Response Rules separately.

## Deferred / not promoted

The registry leaves Shadowrocket, Streisand, Koala Clash, Clash Meta Android and Clash Mi as deferred candidates. Their entries appear in one or more Remnawave template/config snapshots, but this pass did not establish a stable, current first-party URI contract (or exact core/response mapping) for the app/version. They should be added only after checking the app’s own docs or source and testing an actual import.

## Validation boundary

Repository tests validate registry shape, placeholder compatibility and the separation between URI schemes and Remnawave response types. They do not launch native apps. Final validation still requires real devices/VMs, a live test subscription URL and current client versions.