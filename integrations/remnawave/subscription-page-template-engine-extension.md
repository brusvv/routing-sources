# Proposed upstream change: URL-encoded subscription-page placeholders

This is a proposal for the Remnawave upstream repositories. It is not applied by this repository.

## 1. remnawave/backend

File: `libs/subscription-page/constants/template-keys.constant.ts`

Current source defines the template-key union from `SUBSCRIPTION_PAGE_TEMPLATE_KEYS`. Append the following keys, preserving the existing entries:

```ts
export const SUBSCRIPTION_PAGE_TEMPLATE_KEYS = [
    'USERNAME',
    'SUBSCRIPTION_LINK',
    'HAPP_CRYPT3_LINK',
    'HAPP_CRYPT4_LINK',
    'INCY_CRYPT1_LINK',
    'USERNAME_ENCODED',
    'SUBSCRIPTION_LINK_ENCODED',
] as const;
```

This updates the exported `TSubscriptionPageTemplateKey` automatically because it is derived from this array. Publish a new `@remnawave/subscription-page-types` version after the change.

## 2. remnawave/subscription-page

The current frontend dependency is `@remnawave/subscription-page-types@0.5.1`. Bump it to the newly published package version before adding the new keys to the formatter.

File: `frontend/src/shared/utils/template-engine.ts`

Inside the object passed to `replaceLazy`, keep all existing values and append:

```ts
USERNAME_ENCODED: () => encodeURIComponent(metaInfo.username),
SUBSCRIPTION_LINK_ENCODED: () => encodeURIComponent(metaInfo.subscriptionUrl),
```

Full surrounding method for context:

```ts
static formatWithMetaInfo(
    template: string,
    metaInfo: { subscriptionUrl: string; username: string }
): string {
    return this.replaceLazy(template, {
        USERNAME: metaInfo.username,
        SUBSCRIPTION_LINK: metaInfo.subscriptionUrl,
        HAPP_CRYPT3_LINK: () =>
            createHappCryptoLink(metaInfo.subscriptionUrl, 'v3', true) || 'unknown',
        HAPP_CRYPT4_LINK: () =>
            createHappCryptoLink(metaInfo.subscriptionUrl, 'v4', true) || 'unknown',
        INCY_CRYPT1_LINK: () => encryptLink(metaInfo.subscriptionUrl),
        USERNAME_ENCODED: () => encodeURIComponent(metaInfo.username),
        SUBSCRIPTION_LINK_ENCODED: () => encodeURIComponent(metaInfo.subscriptionUrl),
    })
}
```

## 3. Compatibility and tests

- Existing `USERNAME`, `SUBSCRIPTION_LINK`, HAPP and INCY placeholders must keep their current behavior. No silent change from raw to encoded values.
- Add formatter tests confirming the encoded placeholder uses `encodeURIComponent` for the whole value, including `:`, `/`, `?`, `&`, `#`, spaces and non-ASCII usernames.
- Add regression tests confirming existing raw placeholders remain unchanged.
- Add installation-guide tests for a button with type `subscriptionLink`, ensuring the final deep link is passed to the existing click handler.
- Run the subscription-page TypeScript typecheck and build after upgrading the type package.
- Keep the browser copy-link and QR flows using the normal HTTPS subscription URL; only the outer app deep-link parameter is encoded.

## 4. Example buttons after the upstream change

```json
[
  {
    "type": "subscriptionLink",
    "link": "clash://install-config?url={{SUBSCRIPTION_LINK_ENCODED}}"
  },
  {
    "type": "subscriptionLink",
    "link": "stash://install-config?url={{SUBSCRIPTION_LINK_ENCODED}}"
  },
  {
    "type": "subscriptionLink",
    "link": "sing-box://import-remote-profile?url={{SUBSCRIPTION_LINK_ENCODED}}#Remnawave"
  },
  {
    "type": "subscriptionLink",
    "link": "v2rayng://install-config?name={{USERNAME_ENCODED}}&url={{SUBSCRIPTION_LINK_ENCODED}}"
  }
]
```

These are import links, not connection-control commands. The app still fetches the ordinary HTTPS subscription URL, and Remnawave still selects the response body via User-Agent / Response Rules.
