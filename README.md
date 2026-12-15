# MCPlay

A browser-based playground for testing [Model Context Protocol](https://modelcontextprotocol.io) servers. Connect to a remote MCP server over streamable HTTP, browse its tools, resources and prompts, run them, and watch the raw JSON-RPC traffic. It includes a step-by-step OAuth 2.1 + PKCE debugger that follows the MCP authorization discovery flow, and a token inspector that shows what a token actually grants, with scope step-up and refresh-token support. It can also connect as a **system agent** (client credentials, with a secret or a signed key) or as a **user via enterprise IdP** (a pasted ID-JAG), and compare what each identity is allowed to do.

No build step, no dependencies. The app is a single file, `index.html`. The list of servers lives in `servers.json` next to it, so you can add servers without touching the source. The app icon lives in `icons/` (plus `manifest.webmanifest`), and the in-app logo is inlined in `index.html`.

## Run it

OAuth redirects need `http(s)`, and `servers.json` is loaded with `fetch`, so don't open the file directly (`file://`). Serve the folder instead:

```bash
npx serve -l 8080 .
```

Then open <http://localhost:8080/index.html>. A hosted copy is available at <https://moosylog.github.io/mcplay>.

When you host it, deploy `servers.json`, `manifest.webmanifest` and the `icons/` folder in the same folder as `index.html`. Links to the icons are relative, so it also works under a sub-path such as GitHub Pages. Without the icon files the app still works, the tab just has no icon. `python3 dev/make_icons.py` regenerates the PNG and ICO files from the same shapes as `icons/icon.svg`.

## Features

| View | What it does |
| --- | --- |
| **Servers** | One card per server, showing its connection status (a green **Connected** badge with the tool, resource and prompt counts in bold when connected), endpoint, auth mode, scopes and token state (valid, expiring, expired, rejected). The card's main buttons are **Connect** or **Disconnect** (which also forgets the token, see [Resetting the token](#resetting-the-token)) and, for OAuth servers with a token, **Inspect token**. A short `description` from `servers.json` sits under the name, and a **Copy** button sits next to the endpoint URL, a system agent that cannot connect yet says what it needs (client ID, secret or signing key) under its name, and the badge top right says who acts: **User**, **User via IdP**, **System agent**, **Bearer** or **No auth**. The **⋯** menu holds **Edit**, **Add identity** (copies a server so you can authorize it with different scopes or a different client name), **Disconnect, keep token** (while connected), **Reset token** (while disconnected, with a saved token) and **Delete**. **Connect all** and **Add server** are at the top, and the **⋯** menu there has **Disconnect all** and **Reset servers**, which clears everything saved in the browser and reloads `servers.json`. |
| **Tools** | Lists the server's tools in a scrolling list with search (every word must match; names, parameters and descriptions, name hits first), a prefix filter, A–Z sort and a match count. Press `/` to search, `↑`/`↓` to move, `Enter` to jump to the form, `Esc` to clear. Resources and Prompts work the same way, and paginated lists (`nextCursor`) are loaded in full. Builds an input form from each tool's `inputSchema` (strings, numbers, booleans, enums, and JSON for objects and arrays). Results show as a table when they are an array of objects, or as syntax-colored JSON, with a **Raw JSON** tab for the full response. If a call fails with a `401` or `403`, the re-authorize options appear under the output. |
| **Resources** | Lists resources and reads them with `resources/read`. Text, JSON and binary (`blob`) contents are shown; images inline, other blobs as a download. |
| **Prompts** | Lists prompts, takes their arguments (remembered per prompt), and calls `prompts/get`. Each returned message is shown with its role. |
| **Compare** | Runs the same tool call, or a grid of scenarios, under several connected identities and shows where the results differ. See [Compare](#compare). A `403` column also shows which scope the server asked for. |
| **OAuth debugger** | Runs the OAuth flow one step at a time and shows each response. You can edit the redirect URI, client ID, scopes and authorization code by hand. A sixth step exercises the refresh token. |
| **Token inspector** | Decodes the access token and shows its scopes, subject, expiry and any `act` or `azp` claims. For opaque tokens it shows the `scope` and `expires_in` from the token response. Refresh the token, change its scopes, or step up from here. See [Tokens, scopes and step-up](#tokens-scopes-and-step-up). |
| **Logs** | Every request and response, with timing and a filter. Requests show the method, URL, headers and body, so you can see the `Authorization`, `Mcp-Session-Id` and `MCP-Protocol-Version` headers that were actually sent. The access token in request headers is shortened in the log (prefix, suffix and length). SSE events appear as they arrive. The most recent 150 matching entries are shown. |

## Interface niceties

- **Ctrl/Cmd+K** searches views, servers, tools and themes.
- **Screen-aware layout.** The window width picks phone (bottom tab bar), compact (icon rail), desktop or wide. The detected size shows under the theme switch.
- **Actions stay in place.** Every view header stays at the top while the page scrolls, so **Connect all**, **Run grid**, **Run step N** and the log filter never scroll away. On Tools, Resources and Prompts the request bar (name on the left, **Run tool** / **Read resource** / **Get prompt** on the right) sits at the top of the pane and the response bar (Formatted, Raw JSON, status, time, Copy) at the top of the output. Only the form and the result body scroll.
- **Form and response.** With room, they sit side by side; otherwise the response sits under the form. Drag the splitters (or focus one and use the arrow keys) to resize the list, the form and the response; double-click a splitter to reset it. Sizes are remembered in this browser. **Ctrl/Cmd+B** hides or shows the list, which gives the form and response room to sit side by side on smaller screens. On a phone the actions sit above the tab bar, with **Parameters** and **Response** tabs; the app switches to Response when a call finishes.
- **Alt+1 … Alt+8** switch views (hover a sidebar item to see its number). Clicking the connection pill goes to Servers.
- **Light and dark theme.** The sun/moon button next to the logo switches between light and dark. Until you click it, MCPlay follows your system (Auto) and changes with it while the page is open. **Alt+T** cycles Auto, Light and Dark from anywhere, and Ctrl/Cmd+K → **Auto theme** goes back to following the system. Your choice is remembered, it is applied before the page paints (no flash of the wrong theme), and **Reset servers** does not change it. Colors are CSS variables, so a new color belongs in both the `:root` and `:root[data-theme=light]` blocks.
- **Ctrl/Cmd+Enter** runs the main action of the view from anywhere on the page: the selected tool, resource or prompt, **Run under each identity** in Compare, and the next step in the OAuth debugger. Required parameters are checked first and highlighted inline.
- **Cancel.** While a tool, resource or prompt call runs, its button turns into **Cancel** (or press **Esc**). MCPlay aborts the request and, on a server with a session, sends `notifications/cancelled` for it. The cancel shows in Logs.
- **Status bar** along the bottom: the active server, the negotiated MCP version, the session ID (click to copy), a countdown to token expiry (click for the Token inspector), the last call with its time, and the traffic count. Hidden on phones.
- **Traffic panel.** **Ctrl+\`** (also on Mac) or **Traffic** in the status bar opens a panel docked at the bottom, like a browser console: newest entry last, a filter, **Errors only**, and an entry opens to show the full request or response. Drag its top edge to resize. The Logs view is still there for full-screen use.
- **Arguments: Form or JSON.** The **Form | JSON** switch in the request bar edits the same arguments either way. Arguments are remembered per server and tool, and so is the choice of editor. Switching JSON → Form keeps every field the form has and says which keys it left out.
- **Forms from the schema.** Nested objects get their own group of fields, `$ref`/`$defs` are followed, a nullable `anyOf` becomes one field, defaults are filled in, examples become placeholders, and the description, range, length and default show under each field. Before a call, the arguments are checked against `inputSchema` (required, type, enum, minimum/maximum, min/max length, pattern, `email`/`uri`/`date`/`date-time` formats, `additionalProperties: false`); problems show on the field. **Send anyway** sends the call as it is, to see how the server copes.
- **History** (request bar): the last 20 calls per server and tool with their result and time. Click one to load its arguments, or **Run** to call it again. **Copy as JSON-RPC** and **Copy as curl** copy the request MCPlay sends, with the same headers; curl uses `$MCP_TOKEN` instead of the token.
- **Tool annotations** show as badges in plain words, in the list and the request bar. Hover a badge for the MCP field behind it. Only hints the server sets are shown.

  | Badge | MCP annotation |
  | --- | --- |
  | read-only | `readOnlyHint: true` |
  | can delete data | `destructiveHint: true` (and not read-only). MCPlay asks before running it; **Don't ask again** lasts until reload. |
  | safe to retry | `idempotentHint: true`, on a tool that changes data without deleting it. On read-only tools it goes without saying, and next to "can delete data" it would read as a contradiction, so there it is in the tooltip instead. |
  | uses outside services | `openWorldHint: true` |
  | structured output | the tool has an `outputSchema` |
- **Progress.** Tool calls send a `progressToken`. While a call runs, the output shows the elapsed time and a progress bar driven by `notifications/progress` (indeterminate until the server sends a total).
- **Results.** A **Success**/**isError** chip, the time, **Find in result** (filters table rows, finds keys and values in the JSON tree, highlights text; Enter for next, Shift+Enter for previous) and **Copy** (the active tab). **Formatted** shows every content item: text (JSON as a table or a collapsible tree), images, audio, embedded resources and resource links (with **Read**). **Structured** shows `structuredContent`, and the chip says whether it matches the tool's `outputSchema` (or that it is missing). **Raw JSON** is a collapsible tree.
- **Deep links.** The address bar holds the view, server and item (`#view=tools&server=crm&item=list_deals`), so a link opens that tool, and a reload brings you back to it. If the server is not connected yet, the page offers to connect it and then selects the item.
- **? key** shows the keyboard shortcuts.
- **Accessible results.** The result is announced to screen readers (status, rows, time). After a click on Run, focus moves to the result; after Ctrl+Enter it stays in the form.
- **Demo server.** **Try the demo server** (on Servers, in empty views, and in the Servers **⋯** menu) adds **MCPlay demo**, a server that runs inside the page: no network, no setup. Its tools show annotations, nested forms, structured output (valid and broken), images, audio, resource links, progress, cancel, a destructive tool and an `isError` result; it also has resources and prompts. Its URL is `https://demo.mcplay.invalid/mcp`, which MCPlay answers itself.
- **Connect** shows a spinner and a pulsing status dot while a server is connecting.
- Toasts appear at the bottom left of the content, clear of the actions and the output. Error toasts stay longer and any toast closes on click. Failed log entries open by default and every log entry has a **Copy** button.

## Servers and authentication

Each server has a name, an MCP endpoint URL, an auth mode and (for OAuth and client credentials) a scope string.

| Auth mode | Behaviour |
| --- | --- |
| `oauth` | Runs the OAuth flow below and sends the resulting access token as a bearer token. |
| `client_credentials` | A **system agent**: authenticates as itself with a client ID and a secret you type in, gets a short-lived scoped token from the token endpoint, and sends it as a bearer token. No user, no redirect, no refresh token. See [System agents](#system-agents-client-credentials). |
| `id_jag` | A **user via enterprise IdP**: you paste an ID-JAG, MCPlay redeems it with the JWT bearer grant. See [User via enterprise IdP](#user-via-enterprise-idp-id-jag). |
| `bearer` | Sends the token you paste into the server's edit dialog. The token inspector can still decode it if it is a JWT. |
| `none` | Sends no `Authorization` header. |

### The server list (`servers.json`)

The servers MCPlay offers come from `servers.json`, which is read every time the page loads:

```json
{
  "servers": [
    {
      "id": "crm",
      "name": "CRM Demo",
      "url": "https://crm-mcp-demo.moosylog.workers.dev/mcp",
      "auth": "oauth",
      "scopes": "crm:read crm:write"
    },
    {
      "name": "Local dev",
      "url": "http://localhost:3000/mcp",
      "auth": "none"
    }
  ]
}
```

| Field | Required | Notes |
| --- | --- | --- |
| `url` | Yes | The MCP endpoint. Entries without one are skipped. |
| `name` | Yes, unless `id` is set | Display name. |
| `description` | No | One or two sentences shown on the server card, clamped to 2 lines (160 characters max, longer text is cut). Also editable in the server dialog. A server already saved in the browser without a description picks it up from `servers.json`; once you edit it in the UI, your text wins. |
| `id` | No | Stable identifier. If omitted, it is made from `name`. It is lowercased and anything other than letters, digits, `-` and `_` becomes `-`. If two entries end up with the same id, the first one is used. |
| `auth` | No | `oauth`, `client_credentials`, `id_jag`, `bearer` or `none`. Defaults to `oauth`. |
| `scopes` | No | Space-separated OAuth scopes. These are pre-checked in the scope picker when you connect. If empty, the `scope` from the server's `WWW-Authenticate` challenge is pre-checked when it has one. Your choice in the picker is saved back to the server, so it is the starting point next time. |
| `clientName` | No | Name sent at client registration. Defaults to `MCPlay`. |
| `clientId` | No | Leave empty for `oauth` (it is registered for you). For `client_credentials` it is the agent's client ID, for example `forecast-bot`; for `id_jag` it is MCPlay's client ID at the authorization server. A client ID is not a secret. |
| `clientAuth` | No | `client_credentials` and `id_jag`. `basic` (default, `client_secret_basic`: `Authorization: Basic`) or `post` (`client_secret_post`: secret in the request body). |
| `authMethod` | No | `client_credentials` and `id_jag`. `secret` (default), `jwt` (signed key, `private_key_jwt`) or, for `id_jag` only, `none`. |
| `protocol` | No | MCP protocol version: `2026-07-28`, `2025-11-25`, `2025-06-18`, `2025-03-26` or `2024-11-05`. Empty (default) means auto-detect. Also in the server dialog. |
| `token` | No | Leave this empty. See [Storage and security](#storage-and-security). |

There is no `secret` field. A client secret in `servers.json` would be ignored, and it would be public anyway.

Beside `servers`, the file can have a top-level `scenarios` array of preset [Compare](#compare) calls, each with a `tool`, an optional `name` and optional `args`:

```json
"scenarios": [{ "name": "Who am I", "tool": "whoami_permissions", "args": {} }]
```

Entries without a `tool` are skipped. Presets are read on every load, so editing them needs no reset.

Nothing about the user or the token is hardcoded: the user identity is decided by your server during authorization. Keep `id` stable once people have used a server, because the id is what links a server to its saved state in the browser.

### How saved changes interact with `servers.json`

Changes you make in the UI (adding, editing or deleting servers, scopes, tokens, client IDs) are saved in the browser's localStorage. On each load MCPlay combines the two sources:

- **A server already saved in the browser wins** over its entry in `servers.json`. If you change the URL or scopes of an existing server in the JSON, browsers that have already saved it keep the old values until they use **Reset servers**.
- **New entries in `servers.json` are added** on the next load, including for browsers that already have saved state.
- **Servers deleted in the UI stay deleted**, even though they are still in `servers.json`.
- **Servers added in the UI** exist only in that browser.

### Resetting servers

**Reset servers** (in the **⋯** menu at the top of the Servers view) asks for confirmation, then:

- clears everything MCPlay saved in the browser: added and edited servers, deleted-server markers, tokens, refresh tokens, client IDs, OAuth state, the custom redirect URI, system agent secrets, signing keys and Compare scenarios you added,
- ends and disconnects any open sessions,
- reloads `servers.json`, so the list is back to exactly what the file contains.

This is also how you pick up edits you made to existing entries in `servers.json`.

### OAuth flow

MCPlay follows the MCP authorization discovery flow and falls back to older behaviour for servers that predate it.

1. **Discover metadata.**
   - Sends an unauthenticated `initialize` and reads the `401` response's `WWW-Authenticate` header (`resource_metadata`, `scope`).
   - Fetches the protected resource metadata (RFC 9728): the `resource_metadata` URL if given, otherwise `/.well-known/oauth-protected-resource` with the endpoint's path, then without it.
   - Fetches the authorization server's metadata (RFC 8414, then OpenID Connect discovery) for the first `authorization_servers` entry. Path-based issuers are handled.
   - If there is no protected resource metadata, it assumes the authorization server is on the MCP server's origin. If no metadata document is found at all, it falls back to `/authorize`, `/token` and `/register`.
   - Warns if the server does not list `S256` for PKCE, or if the metadata names a different `resource` than the URL MCPlay connects to.
   - Remembers the `scopes_supported` lists from both metadata documents, for the scope picker.
2. **Register client.** Dynamic client registration as a public client (`token_endpoint_auth_method: none`, `grant_types: authorization_code, refresh_token`, `client_name` from the server's client name, default `MCPlay`). A saved client ID is reused instead of registering again, unless the registration endpoint, redirect URI or client name has changed.
3. **Authorize.** Redirects to the authorization endpoint with PKCE (`S256`), `state`, the chosen scopes, and `resource` (RFC 8707) set to the MCP server's URL, so the token is bound to that server. When you start from **Connect** or **Run full flow**, the [scope picker](#choosing-scopes-at-connect-time) opens between steps 1 and 2.
4. **Exchange code.** `POST /token` with the `code_verifier` and the same `resource`. The access token, the refresh token (if any), `expires_in` and `scope` from the response are saved.
5. **Connect.** `initialize`, then list tools, resources and prompts.
6. **Refresh** (optional, run by hand). Spends the saved refresh token. In normal use this happens automatically, see [Refreshing](#refreshing).

The redirect URI defaults to the page's own URL (`origin + pathname`) and can be changed in the OAuth debugger. It must match what your server allows.

### Resetting the token

- Connected OAuth server: the card's **Disconnect** button ends the session, disconnects, and clears the saved token, refresh token, token details, pending authorization code and debugger state. The next **Connect** starts clean, so nothing from the last run stays open.
- Connected OAuth server, keeping the token: **Disconnect, keep token** (in the card's **⋯** menu) only ends the session. The saved token stays, so the next **Connect** skips the sign-in.
- Disconnected OAuth server with a saved token: **Reset token** (same menu). The token inspector has the same button.
- **Disconnect all** (in the **⋯** menu at the top of the Servers view) does what the **Disconnect** button does for every connected server.
- Bearer and no-auth servers: **Disconnect** only ends the session. The pasted token is the credential you configured, so it is kept.
- **Reset** in the OAuth debugger also clears the client ID, discovered metadata and resource.
- A `401` from the server does **not** clear the token. It is kept and marked expired, so you can still inspect it. See [Tokens, scopes and step-up](#tokens-scopes-and-step-up).

After a reset, the next **Connect** runs the full OAuth flow again. The saved client ID is reused, so the server's registration list does not grow on every run. Only **Reset** in the debugger (or changing the server URL) forgets it.

These only affect one server. To clear everything, use [Reset servers](#resetting-servers).

### System agents (client credentials)

A server with `auth: client_credentials` connects as a **system agent**: a principal with no human behind it. Its authority is whatever an admin granted that agent, and nothing is inherited from a user. Compare the user flow, where a person logs in at the server and nothing is typed into MCPlay.

| | Delegated agent (`oauth`) | System agent (`client_credentials`) |
| --- | --- | --- |
| What proves identity | A person logging in at the server | A secret held by the agent |
| What you enter in MCPlay | Nothing, the browser redirects away | Client ID and secret |
| Who sees the credential | Only the server's login page | Whoever has the secret **is** the agent |

**Connecting.** **Connect** asks for the client ID and secret (the client ID is prefilled from the server). MCPlay discovers the token endpoint, then sends `POST` with `grant_type=client_credentials`, plus `resource` (RFC 8707) and the server's saved `scope`. With `clientAuth: basic` the credentials go in an `Authorization: Basic` header, form-encoded first as RFC 6749 §2.3.1 asks. With `post` they go in the body. The Logs show the request with the secret hidden and the access token shortened.

**No refresh token.** When the token is within 30 seconds of expiry, or the server answers `401`, MCPlay authenticates again with the secret, once, and retries the call. The Logs say why (`about to expire`, `after 401`, `token was rejected earlier`, `manual`). Parallel calls share one token request.

**Where the secret lives.** In `sessionStorage` under `mcplay_cc_<server id>`: this tab only, gone when the tab closes, never in the saved server and never in `localStorage`. The card shows `held for this tab` or `not entered`. In the card's **⋯** menu, **Change secret…** replaces the client ID or secret, **Forget secret** removes the secret (the token stays until it expires), and **Disconnect** clears the token only (the secret stays, so **Connect** gets a new token straight away). The secret is also forgotten when you delete the server, change its URL, auth mode or client ID, or use **Reset servers**. **Add identity** copies the server without a secret.

**Rejected credentials.** If the token endpoint answers `invalid_client` (or `401`), MCPlay stops retrying and the next **Connect** asks for the credentials again. **Connect all** skips that server.

**Token inspector.** Shows a **Principal** card (channel `mcp_system`, client ID, client authentication method, whether a secret is held) above the usual token and scope details. **Get new token** authenticates again. A `403 insufficient_scope` offers **Request a token with …**, which adds the scope to the server and asks for a new token. The server may still refuse, because an admin decides what an agent may hold.

**OAuth debugger.** For these servers it shows four steps: discover metadata (with warnings when `grant_types_supported` or `token_endpoint_auth_methods_supported` lack what you chose; missing fields are only warnings), credentials, request token, connect. There is no redirect URI or authorization code.

**After editing `servers.json`.** New entries are added on the next load, but a browser that already saved a server keeps its old scopes and client ID until you use **Reset servers**.

### Compare

Connect two or more identities. Each is labelled `delegated (user)` or `system agent`, with its client ID.

- **Run under each selected identity** runs one call in parallel.
- **Add to grid** saves the call in the form as a scenario (in `localStorage`; Reset servers removes it). **Run grid** runs every scenario under every selected identity and outlines the cells that differ.
- Grid calls run one at a time. Writes are real, so one identity’s write changes what the next one sees.
- A tool missing from an identity’s `tools/list` is still called and marked **not listed**, which shows whether the server enforces access.
- Preset scenarios go in `servers.json`: `"scenarios": [{ "name": "…", "tool": "…", "args": {} }]`.

### Signed key (`private_key_jwt`)

Choose **Signed key** as the credential. On Connect, generate an ES256 key pair (or import a private JWK), copy the public key and register it with the authorization server. The private key is stored non-extractable in IndexedDB and is deleted with the server, on URL or auth mode change, and by Reset servers. Each token request signs a new 60 second assertion whose `aud` is the issuer identifier ([RFC 10070](https://www.rfc-editor.org/rfc/rfc10070)). The OAuth debugger shows it and lets you override claims to see failures.

### User via enterprise IdP (ID-JAG)

A server with `auth: id_jag` connects as a **user whose access the company's identity provider decided**. There is no redirect and no consent screen. It follows the MCP [Enterprise-Managed Authorization](https://modelcontextprotocol.io/extensions/auth/enterprise-managed-authorization) extension (revision 2026-07-28) and [draft-ietf-oauth-identity-assertion-authz-grant-06](https://datatracker.ietf.org/doc/draft-ietf-oauth-identity-assertion-authz-grant/) (31 October 2026; the extension still links to -04).

MCPlay does **not** talk to your IdP. You get the ID-JAG elsewhere (token exchange at the IdP) and paste it.

**Connecting.** **Connect** discovers the authorization server, asks for the client credentials (the client MCPlay is at *your* authorization server, not at the IdP), then opens the paste dialog. The dialog shows the `audience`, `resource` and `client_id` your IdP has to put in the grant, takes either the JWT or the whole token exchange response, and decodes it. It warns about:

- `typ` other than `oauth-id-jag+jwt`, `alg: none`, or a missing required claim (`iss`, `sub`, `aud`, `client_id`, `jti`, `exp`, `iat`),
- an expired or nearly expired grant, or `iat`/`nbf` in the future,
- `aud` that is not exactly the authorization server's issuer,
- `resource` that does not include this server's resource identifier (the value in the protected resource metadata, compared as an exact string),
- `client_id` that differs from the one MCPlay authenticates as, and `cnf` (key binding, which MCPlay does not support).

Warnings never block: the button becomes **Send anyway**, so you can check that the server refuses a bad grant. The signature is not verified.

**The request** is `grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer` and `assertion`, plus client authentication. There is no `resource` or `scope` parameter, both travel inside the ID-JAG. If your server wants more, the dialog has **Extra token request parameters**.

**Client authentication** is chosen in the server dialog: `client_secret_basic`, `client_secret_post`, a signed key (`private_key_jwt`), or **None**. None sends only `client_id`. The draft requires the server to refuse that unless the ID-JAG is key bound, so use it as a negative test or for a server that accepts public clients.

**Where the ID-JAG lives.** In memory only. It is never written to `localStorage` or `sessionStorage`, it is hidden in the Logs (which keep `iss`, `aud`, `client_id`, `resource`, `scope`, `jti` and `exp`), and a reload drops it. It is also forgotten when you delete the server, change its URL, auth mode or client ID in the server dialog, use **Forget ID-JAG**, or **Reset servers**. **Reset token** on a disconnected server keeps it, while the card's **Disconnect** button and **Disconnect all** drop it too, so the next **Connect** asks for a new one.

**Renewal.** There is no refresh token (one sent by the server is ignored, with a log entry). While the grant is unexpired, MCPlay sends it again when the access token is about to expire or after a `401`. A server that accepts each `jti` only once answers `invalid_grant`; MCPlay then stops resending and the next **Connect** asks for a new one. **Paste ID-JAG…** (card menu or Token inspector) gets a new token at any time.

**Elsewhere.** The Token inspector shows a Principal card with the user (`sub`) and IdP (`iss`) from the grant. The OAuth debugger has five steps: discover, client credentials, ID-JAG, request token, connect. Compare labels the identity `user via enterprise IdP`. MCPlay declares `io.modelcontextprotocol/enterprise-managed-authorization` in its capabilities for this mode only.

#### What the authorization server must accept

| Area | Requirement |
| --- | --- |
| Metadata | `issuer` identical to the value in `authorization_servers`; `grant_types_supported` with `urn:ietf:params:oauth:grant-type:jwt-bearer`; `authorization_grant_profiles_supported` with `urn:ietf:params:oauth:grant-profile:id-jag`. The protected resource metadata names the issuer and the exact `resource`. |
| Request | `POST` form to the token endpoint: `grant_type` and `assertion`. |
| Client | Authenticated as registered. Neither authentication nor a key-bound grant: `invalid_client`. |
| ID-JAG | `typ` is `oauth-id-jag+jwt`; signature by a trusted IdP (keys from the issuer's `jwks_uri`; `RS256` required, `ES256` recommended); trusted `iss` (and `tenant` for a multi-tenant IdP); `aud` is your issuer, a string or a one-element array; `client_id` is the authenticated client; `exp` in the future; optionally single-use `jti`. |
| Authorization | Every `resource` in the grant is one you govern, and the token is restricted to it. Grant the `scope` or a subset, by local policy. Resolve the user from `iss` + `sub` (`email` or `aud_sub` can help). |
| Response | `access_token`, `token_type`, `expires_in`, `scope`. No refresh token. |
| Errors | `invalid_grant` for a bad grant, `access_denied` for a user or client that is not allowed. |
| Browser | MCPlay calls the token endpoint from a web page: CORS must allow its origin, `POST` and the `Authorization` header. |

## Tokens, scopes and step-up

### Choosing scopes at connect time

**Connect** on an OAuth server that has no usable token runs discovery, then opens a dialog with one checkbox per scope. The list combines:

- the `scopes_supported` of the protected resource and the authorization server (tagged *advertised*),
- the server's configured scopes (*configured*),
- the `scope` from the server's `WWW-Authenticate` challenge (*server hint*),
- scopes from the current token and any scope the server just asked for, when you re-authorize.

Configured scopes start checked. Add any other scope with the field at the bottom, then press **Authorize**. Cancel leaves everything as it was. Your selection is saved as the server's scopes. You can also edit the scopes directly in the OAuth debugger, which is what step 3 uses.

### Token inspector

Pick a server at the top of the view. It shows:

- **State:** valid, expiring (under a minute), expired, or rejected by the server, with a live countdown. Also whether the token is a JWT or opaque, and whether a refresh token is held.
- **JWT access tokens:** `sub`, `scope` (or `scp`), `exp`, `azp` and `act`, plus `iss`, `aud`, `client_id`, `iat`, `nbf`, `jti` and the header when present. `azp` and `act` always get a row, marked absent if the token has none. `act` is shown as a chain with the current actor first. **All claims** shows the raw payload. Decoding happens locally and the signature is not verified.
- **Opaque tokens:** nothing can be decoded, so it shows the `scope`, `expires_in`, expiry time and `token_type` from the token response.
- **Scopes:** what the token holds and where that came from (the JWT claim, the token response, or, flagged as assumed, the request). Scopes that were requested but not granted are marked, as are scopes granted beyond the request.

From here you can **Refresh token**, **Change scopes…** (opens the picker with the current scopes checked), **Reset token**, or type one scope into the field and press **Re-authorize with added scope**.

If the token response had no `refresh_token`, the inspector says so. Some servers only issue one when the `offline_access` scope is requested.

### Refreshing

When a server has a refresh token, MCPlay uses it instead of starting over:

- Before a request, if the token expires within 30 seconds, or was rejected earlier.
- After a `401`, once, followed by a retry of the same request.
- When you press **Connect** on a server whose token is expired or rejected.
- When you press **Refresh token** in the inspector, or run step 6 in the debugger.

Parallel requests share one refresh call, so a rotated refresh token is not spent twice. A new refresh token in the response replaces the old one. The request sends the saved client ID and the `resource`, and no `scope`, so the scopes stay the same. If the server answers `invalid_grant`, the refresh token is dropped and the next **Connect** runs the full flow. All of this is visible in the Logs, with the refresh token shortened.

### Expired and rejected tokens

A `401` marks the token expired instead of deleting it. The server card and the inspector show the state, and the inspector keeps the `WWW-Authenticate` details of the last rejection (`error`, `error_description`) with **Refresh token** and **Re-authorize** buttons. **Connect** refreshes when it can and otherwise runs the full flow. The old token is only replaced once a new one has been issued.

### Step-up on `insufficient_scope`

When a request fails with HTTP `403`, MCPlay reads the `error` and `scope` from the `WWW-Authenticate` header (falling back to a JSON error body) and shows what the server asked for. For `insufficient_scope` with a `scope`, the button reads, for example, **Re-authorize with crm:admin**. It appears under the tool output, in the inspector, and the scope is added to the error shown in Compare.

The new authorization asks for the scopes already held, the configured scopes, and the one the server asked for. If the server names no scope, the button opens the scope picker instead. The current token stays in place until the new code is exchanged, so cancelling at the consent screen loses nothing. Afterwards the inspector shows whether the new scope was actually granted.

Step-up reacts to HTTP-level `403` responses only. A tool that reports a missing scope as a normal result with `isError` is not detected.

## Demo script: user vs system agent

A 10 minute walk-through for showing that the same MCP server gives different answers to a person's agent and to a system agent. It assumes the CRM demo server with the two entries from `servers.json` (`crm`, delegated, and `crm-forecast-bot`, a system agent). Replace the angle-bracket parts with real user names and tool names. Only `whoami_permissions` is a preset.

**Before you start.** Have the forecast-bot secret ready (many servers show a secret only once, when it is created or regenerated). Open MCPlay in a fresh tab, and use **⋯ → Reset servers** if you used it before.

1. **Identities, one server.** On **Servers** point out the first two cards (the third, `id_jag`, needs an authorization server that accepts ID-JAGs; see [User via enterprise IdP](#user-via-enterprise-idp-id-jag)). All use the same URL. One says `oauth`, the other `client_credentials` and `Secret: not entered`.
2. **Delegated agent.** Press **Connect** on `CRM Demo`. In the scope picker leave `crm:deals.read` and `crm:deals.write` checked and press **Authorize**. Log in at the CRM as `<user>`. Say: the password went to the CRM, never to MCPlay.
3. **Look at the token.** Open **Token inspector**. Show `sub` (the user), `scope`, and the `azp` and `act` rows. Say: this token is a person's authority, handed to an agent. Note the refresh token.
4. **System agent.** Back on **Servers**, press **Connect** on `CRM: forecast-bot`. Enter the secret. Say: the client ID is not secret, the secret is, and whoever holds it is the agent.
5. **Look at that token.** In **Token inspector** pick the agent. Show the **Principal** card (`mcp_system`, `forecast-bot`, `client_secret_basic`), no user in `sub`, and the note that there is no refresh token.
6. **Logs.** Open **Logs**, filter on `/token`. Show the request with `Basic ••••••` and the shortened access token. Say: the secret is never written to the log or to `localStorage`.
7. **Compare.** Open **Compare**. Both identities show their kind and client ID. Run `whoami_permissions` under each selected identity. The columns differ, and the differing one is outlined.
8. **Scenario grid.** Pick a call from the form and press **Add to grid** for each of: list deals, update a deal stage `<tool>`, delete a deal `<tool>`, read a confidential note `<tool>`. Press **Run grid**. Read the table column by column: what the user may do, and what the agent may do. A cell marked `not listed` means the tool was hidden from that identity but called anyway, which shows whether the server enforces access or only hides tools. Run write scenarios last, since they change data.
9. **Step-up.** Call a tool that needs `crm:admin`. Under the delegated identity the button is **Re-authorize with crm:admin**, and a person can consent to it. Under the agent it is **Request a token with crm:admin**, and the server should refuse, because an admin decides what an agent holds.
10. **Rotate the secret.** In the CRM admin UI regenerate the agent's secret. In MCPlay wait for the token to expire or press **Get new token** in the inspector: the Logs show `invalid_client`, the card says the credentials were rejected, and **Connect all** skips it. Press **Connect**, enter the new secret, and the agent is back. **⋯ → Change secret…** does the same without waiting.
11. **Optional: signed key.** Add an identity (**⋯ → Add identity**). In the dialog that opens, enter the client ID (the copy starts without one) and set **Credential** to **Signed key**. On Connect, generate a key, copy the public JWK, register it for the agent in the CRM, and connect. In the **OAuth debugger** show the decoded assertion, then override `aud` and watch the server refuse it.
12. **Clean up.** **⋯ → Reset servers**. The secret and key are gone from the browser.

## Testing

### Manual test list

Run this after a change to the auth code, against the real CRM (or the mock in `dev/`). The right column says which script covers the item, so you can skip it when the script passed.

| # | Check | Automated by |
| --- | --- | --- |
| 1 | A wrong secret shows `invalid_client`, the card says the credentials were rejected, and the next **Connect** asks again. | `test_system_agent.py` |
| 2 | The secret never appears in **Logs**, not as text and not as Base64 in an `Authorization: Basic` header. | `test_system_agent.py` |
| 3 | The secret is not in `localStorage`. It is in `sessionStorage` under `mcplay_cc_<id>`. | `test_system_agent.py` |
| 4 | The secret is removed when you delete the server, change its URL, change its auth mode or client ID, and by **Reset servers**. | `test_system_agent.py` (URL, Reset servers); delete and auth mode change by hand |
| 5 | A signing key is removed in the same cases, and the private key is not extractable and not in web storage. | `test_jwt.py` (not extractable, not in storage); removal cases by hand |
| 6 | The token renews before it expires (under 30 seconds left) and once after a `401`, and parallel calls share one token request. The Logs give the reason. | `test_system_agent.py` |
| 7 | Both `client_secret_basic` and `client_secret_post` work, including a secret with characters such as `: + / % & =`. | `test_system_agent.py` |
| 8 | A `403 insufficient_scope` offers **Request a token with …** for an agent and **Re-authorize with …** for a user. | `test_system_agent.py` (agent); user by hand |
| 9 | Signed key: a correct assertion connects. A wrong `aud` and a reused `jti` are refused. | `test_jwt.py` |
| 10 | Compare shows both identities with their kind and client ID, the single run highlights the differing column, and the grid marks `not listed` and differing cells. | `test_compare.py` |
| 11 | **Copy** and **Replace** in the signing key dialog, the **Credential** switch in the server dialog, and **Delete key**. | by hand |
| 12 | The delegated flow still works: connect, refresh, reset token, step-up. | by hand |
| 13 | With the real CRM: the agent connects, `whoami_permissions` differs from the user's, and the CRM accepts `ES256` assertions with `aud` set to its issuer. | by hand |
| 14 | ID-JAG: warnings in the paste dialog, the request carries only `grant_type` and `assertion`, the grant is not in storage or Logs, and it is in Compare. | `test_id_jag.py` |
| 15 | ID-JAG with the real CRM and a real IdP: the token is issued, and a wrong signature is refused. | by hand |

### Automated checks (`dev/`)

The scripts in `dev/` drive MCPlay in headless Chromium against a mock CRM. They never touch your real servers (they intercept `servers.json`). They need Node, Python and Playwright for Python (`pip install playwright && playwright install chromium`):

```bash
node dev/mock-crm.js &              # mock CRM on port 8787
python3 -m http.server 8080 &       # MCPlay on port 8080
python3 dev/test_system_agent.py    # secret mode
python3 dev/test_jwt.py             # signed key mode
python3 dev/test_compare.py         # Compare and the scenario grid
python3 dev/test_id_jag.py          # user via enterprise IdP, protocol version choice
python3 dev/test_modern.py          # 2026-07-28 transport and the iss check
python3 dev/test_layout.py          # fixed actions, splitters, shortcuts, cancel (fake server, no mock needed)
python3 dev/test_features.py        # demo server: forms, validation, history, results, progress, dock, deep links
```

Each script prints one `PASS` or `FAIL` line per check and a count at the end. Run `curl localhost:8787/_ctl/reset` between runs if you changed the mock's state by hand. See `dev/README.md` for the mock's test controls.

## Protocol notes

- Transport: JSON-RPC 2.0 over streamable HTTP (`POST` to the endpoint). Both `application/json` and `text/event-stream` responses are handled. SSE responses are read as a stream, and each event is logged as it arrives.
- Version choice: the server dialog's **MCP protocol version** pins one revision. Pinning `2026-07-28` fails instead of falling back; pinning an older one skips `server/discover` and offers it in `initialize` (a different answer from the server is accepted if supported, and logged). Use **Add identity** to compare two versions of one server.
- Version detection (on **Auto**): MCPlay first sends `server/discover` as a `2026-07-28` request. Such a server is used statelessly: no `initialize`, no session, `_meta` on every request, and the `Mcp-Method`, `Mcp-Name` and `Mcp-Param-*` headers.
- Otherwise (including a CORS preflight failure) it falls back to `initialize`, offering `2025-11-25` and accepting `2025-11-25`, `2025-06-18`, `2025-03-26` or `2024-11-05` (the `PROTO` list). On these versions it sends `MCP-Protocol-Version` after `initialize` and keeps `Mcp-Session-Id`. Logs shows the `server/discover` attempt first.
- OAuth: a returned `iss` must match the recorded issuer (RFC 9207), and a missing one is rejected if the server advertises support.
- Not supported yet on `2026-07-28`: `input_required` results, hiding tools with invalid `x-mcp-header` annotations, `application_type` at client registration, and tying saved client IDs to their issuer.
- Disconnecting ends the session with a `DELETE` to the endpoint. A `405` is logged and treated as fine, since servers may refuse client-initiated termination. Reloading the page does not send one.

## Storage and security

Servers, access tokens, refresh tokens, token details (expiry, granted scope, the last `401` or `403` challenge), client IDs and authorization codes are saved in plain text in the browser's localStorage, under `mcplay_v1` (state) and `mcplay_pending` (an in-progress OAuth authorization). **Reset servers** removes both. The Logs show OAuth token endpoint responses in full, including tokens. System agent token responses are logged with the access token shortened, and client secrets and `Authorization: Basic` headers are never logged.

Two things are saved somewhere else:

- A system agent's **client secret** is kept in `sessionStorage` (this tab only, key `mcplay_cc_<server id>`). It is removed by **Reset servers**, and it is never in `localStorage`.
- A **signing key** (`private_key_jwt`) is kept in IndexedDB (database `mcplay_keys`) as a non-extractable key, so page scripts can sign with it but cannot read it back. It survives a reload, and is removed with the server, on a URL or auth mode change, and by **Reset servers**. Only the public JWK is ever shown.

- An **ID-JAG** is kept in memory only. The access token it bought is saved like any other, together with the grant's `sub` and `iss` for display.

Compare scenarios you add are in `localStorage` under `mcplay_v1_scen`. Saved arguments (`mcplay_args`) and call history (`mcplay_hist`, with the arguments of each call) are in `localStorage` too and are cleared by **Reset servers**. The layout (list width, splits, traffic panel) is in `mcplay_layout` and survives Reset servers. The theme choice is in `localStorage` under `mcplay_theme` (absent means Auto); it holds nothing sensitive and **Reset servers** leaves it alone.

Use MCPlay as a development tool, not on a shared machine or with production credentials.

`servers.json` is a static file that anyone who can open the page can also download. Put only non-secret settings in it. Don't commit tokens or client secrets there; enter them in the UI instead, where they stay in that browser.

## Troubleshooting

- **"Opened via file://" warning.** Serve the page over http, as above. `servers.json` can't be loaded from `file://` either.
- **"Could not load servers.json".** The file is missing, isn't next to `index.html`, or isn't valid JSON. MCPlay still works with servers saved in the browser, and you can add servers by hand. The top-level value must be an object with a `servers` array (a bare array also works).
- **A server I added to `servers.json` doesn't show up.** Check that it has a `url`, and that its `id` (or the id made from its `name`) isn't one you deleted earlier in this browser. Use **Reset servers** to bring back deleted ones.
- **A change I made to an existing server in `servers.json` is ignored.** The browser has a saved copy of that server. Use **Reset servers**, or edit the server in the UI.
- **Network or CORS errors.** The server must allow the page's origin, the methods `POST` and `DELETE`, and the `Authorization`, `Content-Type`, `Mcp-Session-Id` and `MCP-Protocol-Version` request headers. It must also expose `Mcp-Session-Id` in `Access-Control-Expose-Headers`, or sessions won't carry over between requests. A `2026-07-28` server must also allow `Mcp-Method`, `Mcp-Name` and any `Mcp-Param-*` headers.
- **Discovery says the `WWW-Authenticate` header is absent, or a 403 doesn't say which scope is needed.** Either the server sent none, or it didn't list `WWW-Authenticate` in `Access-Control-Expose-Headers`, so the browser hides it. Discovery then falls back to the well-known paths, and the step-up button becomes **Choose scopes…**.
- **The server returns 403 or 404 on `MCP-Protocol-Version`, or the preflight fails.** The server doesn't allow that header yet. Add it to `Access-Control-Allow-Headers`.
- **"State mismatch".** The `state` returned by the server didn't match the one MCPlay sent. Start the flow again.
- **Authorization error in the URL.** Check the redirect URI and scopes against what the server allows. The Logs and OAuth debugger views show the exact requests and responses.
- **Token rejected after changing the redirect URI or client name.** A new client is registered automatically in that case. If you pasted a Client ID by hand, it is reused as is, so use the debugger's **Reset** to register a fresh one.
- **The token expired and Connect ran the full OAuth flow.** There is no refresh token, or the server rejected it. Check the token inspector for "no refresh token" and the Logs for the refresh response. Some servers only issue refresh tokens when `offline_access` is requested.
- **A scope I requested is missing from the token.** The server decides what to grant. The inspector lists requested-but-not-granted scopes, and the token response in the Logs shows what came back.
- **System agent: `invalid_client`.** The client ID or secret is wrong, or the secret was regenerated or the agent disabled or expired on the server. Enter the credentials again with **Connect** or **Change secret…**.
- **System agent: token request fails with a network or CORS error.** The token endpoint must allow this origin, the `POST` method and the `Authorization` header (`Access-Control-Allow-Headers`). With `clientAuth: post` there is no `Authorization` header, which is a useful way to tell the two apart.
- **System agent: the token has fewer scopes than requested.** The server decides what the agent may hold. The inspector lists requested-but-not-granted scopes.
- **Signed key: `invalid_client` right after generating a key.** The server does not know the public key yet. Copy the public JWK from the Connect dialog (or the OAuth debugger, step 2) and register it for the agent, with the same `kid`.
- **Signed key: the server rejects the assertion.** Open the OAuth debugger, step 3, and compare the decoded assertion with what the server requires. MCPlay signs with `ES256`, sets `iss` and `sub` to the client ID, and `aud` to the issuer identifier as a single string. The server must accept `ES256` and look the key up by `kid`.
- **Signed key: "metadata issuer … does not match …".** The `issuer` in the authorization server's metadata differs from the authorization server URL MCPlay asked for. The `aud` rule needs them to agree, so fix the server's metadata.
- **Signed key: the key is gone after a URL or auth mode change.** That is intended. Generate or import a key again.
- **Compare: a cell says `not listed`.** The identity's `tools/list` did not include that tool, but MCPlay called it anyway. A successful result means the server does not enforce what it advertises. A `403` means it does.
- **Compare: the grid changed my data.** Grid calls are real calls. Use read-only scenarios, or put the write last.

- **ID-JAG: `invalid_grant`.** The grant failed a check: signature, `aud`, `client_id`, `exp`, `typ`, `resource`, or a reused `jti`. Read `error_description` in the Logs, get a new ID-JAG and paste it.
- **ID-JAG: `access_denied`.** The grant is fine but your server does not allow this user or client. A new ID-JAG will not help.
- **ID-JAG: "metadata issuer … does not match …".** The authorization server metadata names a different issuer than the URL it was fetched for, so MCPlay will not send the grant there.

## Limitations

- Refreshing needs the saved client ID and the server's token endpoint. Tokens are not revoked or introspected (RFC 7662), JWT signatures are not verified, and encrypted (JWE) tokens appear as opaque.
- Step-up detects HTTP `403` only, not `isError` tool results.
- The schema check covers a common subset of JSON Schema (see Interface niceties); `if`/`then`, `dependentRequired`, `patternProperties` and remote `$ref`s are not checked.
- Cancel sends `notifications/cancelled` only on servers with a session; on the stateless `2026-07-28` revision it just closes the request.
- Client to server only. Server-initiated messages (notifications, sampling, elicitation) are shown in the log when they arrive on a response stream, but are not acted on.
- No resumable SSE streams (`Last-Event-ID`) and no standalone `GET` stream.
- Plain HTTP transport only. No stdio servers.
- MCPlay does not declare the `io.modelcontextprotocol/oauth-client-credentials` capability for system agents. A server that insists on that declaration would need it added.
- A client secret is typed again in every new tab. There is no vault.
- ID-JAG: no token exchange with an IdP, no signature verification, and no DPoP or mTLS key binding.
- The scenario grid runs sequentially, so a large grid under many identities is slow, and there is no cancel button other than leaving the Compare view.
- Only the server list can be set from `servers.json`. The redirect URI is set per browser in the OAuth debugger.

## Code layout

Still one file, `index.html`. The script is split into labelled sections, in this order: server list and storage, shell, tokens, auth strategies, client credentials (system agents), signed key, user via enterprise IdP (ID-JAG), MCP transport, OAuth debugger, views, compare, boot.

- **Storage.** Everything saved in the browser goes through the `store` object (`load`, `save`, `clearAll`, `store.pending` for OAuth state that survives the redirect, and `store.theme`). Nothing else calls `localStorage`, apart from the few lines in `<head>` that read the saved theme before the first paint.
- **Auth modes.** Each mode is one entry in the `AUTH` registry, and the transport and connect flow call `authOf(s)` instead of checking `s.auth`. The hooks are documented in the comment above `AUTH`. A new mode is a new entry there, and it shows up in the server dialog and is accepted by `servers.json` automatically.
