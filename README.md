# MCPlay

A browser-based playground for testing [Model Context Protocol](https://modelcontextprotocol.io) servers. Connect to a remote MCP server over streamable HTTP, browse its tools, resources and prompts, run them, and watch the raw JSON-RPC traffic. It includes a step-by-step OAuth 2.1 + PKCE debugger that follows the MCP authorization discovery flow, and a token inspector that shows what a token actually grants, with scope step-up and refresh-token support.

No build step, no dependencies. The app is a single file, `index.html`. The list of servers lives in `servers.json` next to it, so you can add servers without touching the source.

## Run it

OAuth redirects need `http(s)`, and `servers.json` is loaded with `fetch`, so don't open the file directly (`file://`). Serve the folder instead:

```bash
npx serve -l 8080 .
```

Then open <http://localhost:8080/index.html>. A hosted copy is available at <https://moosylog.github.io/mcplay>.

When you host it, deploy `servers.json` in the same folder as `index.html`.

## Features

| View | What it does |
| --- | --- |
| **Servers** | One card per server, showing its connection status (with tool, resource and prompt counts when connected), endpoint, auth mode, scopes and token state (valid, expiring, expired, rejected). The card's main buttons are **Connect** or **Disconnect** and, for OAuth servers with a token, **Inspect token**. The **⋯** menu holds **Edit**, **Add identity** (copies a server so you can authorize it with different scopes or a different client name), **Reset token** and **Delete**. **Connect all** and **Add server** are at the top, and the **⋯** menu there has **Reset servers**, which clears everything saved in the browser and reloads `servers.json`. |
| **Tools** | Lists the server's tools, with a filter box. Builds an input form from each tool's `inputSchema` (strings, numbers, booleans, enums, and JSON for objects and arrays). Results show as a table when they are an array of objects, or as syntax-colored JSON, with a **Raw JSON** tab for the full response. If a call fails with a `401` or `403`, the re-authorize options appear under the output. |
| **Resources** | Lists resources and reads them with `resources/read`. |
| **Prompts** | Lists prompts, takes their arguments, and calls `prompts/get`. |
| **Compare** | Runs the same tool call under several connected identities and shows where the results differ. A `403` column also shows which scope the server asked for. |
| **OAuth debugger** | Runs the OAuth flow one step at a time and shows each response. You can edit the redirect URI, client ID, scopes and authorization code by hand. A sixth step exercises the refresh token. |
| **Token inspector** | Decodes the access token and shows its scopes, subject, expiry and any `act` or `azp` claims. For opaque tokens it shows the `scope` and `expires_in` from the token response. Refresh the token, change its scopes, or step up from here. See [Tokens, scopes and step-up](#tokens-scopes-and-step-up). |
| **Logs** | Every request and response, with timing and a filter. Requests show the method, URL, headers and body, so you can see the `Authorization`, `Mcp-Session-Id` and `MCP-Protocol-Version` headers that were actually sent. The access token in request headers is shortened in the log (prefix, suffix and length). SSE events appear as they arrive. The most recent 150 matching entries are shown. |

## Servers and authentication

Each server has a name, an MCP endpoint URL, an auth mode and (for OAuth) a scope string.

| Auth mode | Behaviour |
| --- | --- |
| `oauth` | Runs the OAuth flow below and sends the resulting access token as a bearer token. |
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
| `id` | No | Stable identifier. If omitted, it is made from `name`. It is lowercased and anything other than letters, digits, `-` and `_` becomes `-`. If two entries end up with the same id, the first one is used. |
| `auth` | No | `oauth`, `bearer` or `none`. Defaults to `oauth`. |
| `scopes` | No | Space-separated OAuth scopes. These are pre-checked in the scope picker when you connect. If empty, the `scope` from the server's `WWW-Authenticate` challenge is pre-checked when it has one. Your choice in the picker is saved back to the server, so it is the starting point next time. |
| `clientName` | No | Name sent at client registration. Defaults to `MCPlay`. |
| `clientId`, `token` | No | Leave these empty. See [Storage and security](#storage-and-security). |

Nothing about the user or the token is hardcoded: the user identity is decided by your server during authorization. Keep `id` stable once people have used a server, because the id is what links a server to its saved state in the browser.

### How saved changes interact with `servers.json`

Changes you make in the UI (adding, editing or deleting servers, scopes, tokens, client IDs) are saved in the browser's localStorage. On each load MCPlay combines the two sources:

- **A server already saved in the browser wins** over its entry in `servers.json`. If you change the URL or scopes of an existing server in the JSON, browsers that have already saved it keep the old values until they use **Reset servers**.
- **New entries in `servers.json` are added** on the next load, including for browsers that already have saved state.
- **Servers deleted in the UI stay deleted**, even though they are still in `servers.json`.
- **Servers added in the UI** exist only in that browser.

### Resetting servers

**Reset servers** (in the **⋯** menu at the top of the Servers view) asks for confirmation, then:

- clears everything MCPlay saved in the browser: added and edited servers, deleted-server markers, tokens, refresh tokens, client IDs, OAuth state and the custom redirect URI,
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

- Connected OAuth server: **Disconnect & reset token** (in the card's **⋯** menu) ends the session, disconnects, and clears the saved token, refresh token, token details, pending authorization code and debugger state.
- Disconnected OAuth server with a saved token: **Reset token** (same menu). The token inspector has the same button.
- **Reset** in the OAuth debugger also clears the client ID, discovered metadata and resource.
- A `401` from the server does **not** clear the token. It is kept and marked expired, so you can still inspect it. See [Tokens, scopes and step-up](#tokens-scopes-and-step-up).

After a reset, the next **Connect** runs the full OAuth flow again. The saved client ID is reused, so the server's registration list does not grow on every run. Only **Reset** in the debugger (or changing the server URL) forgets it.

These only affect one server. To clear everything, use [Reset servers](#resetting-servers).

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

## Protocol notes

- Transport: JSON-RPC 2.0 over streamable HTTP (`POST` to the endpoint). Both `application/json` and `text/event-stream` responses are handled. SSE responses are read as a stream, and each event is logged as it arrives.
- Version negotiation: `initialize` offers `2025-11-25` and client info `mcplay 1.1.0`. MCPlay accepts the server's answer if it is one of `2025-11-25`, `2025-06-18`, `2025-03-26` or `2024-11-05`, and otherwise stops with an error. The list is the `PROTO` constant in `index.html`.
- Sends the negotiated version as the `MCP-Protocol-Version` header on every request after `initialize`.
- Keeps the `Mcp-Session-Id` header from the server and sends it on later requests.
- Disconnecting ends the session with a `DELETE` to the endpoint. A `405` is logged and treated as fine, since servers may refuse client-initiated termination. Reloading the page does not send one.

## Storage and security

Servers, access tokens, refresh tokens, token details (expiry, granted scope, the last `401` or `403` challenge), client IDs and authorization codes are saved in plain text in the browser's localStorage, under `mcplay_v1` (state) and `mcplay_pending` (an in-progress OAuth authorization). **Reset servers** removes both. The Logs show token endpoint responses in full, including tokens. Use MCPlay as a development tool, not on a shared machine or with production credentials.

`servers.json` is a static file that anyone who can open the page can also download. Put only non-secret settings in it. Don't commit tokens or client secrets there; enter them in the UI instead, where they stay in that browser.

## Troubleshooting

- **"Opened via file://" warning.** Serve the page over http, as above. `servers.json` can't be loaded from `file://` either.
- **"Could not load servers.json".** The file is missing, isn't next to `index.html`, or isn't valid JSON. MCPlay still works with servers saved in the browser, and you can add servers by hand. The top-level value must be an object with a `servers` array (a bare array also works).
- **A server I added to `servers.json` doesn't show up.** Check that it has a `url`, and that its `id` (or the id made from its `name`) isn't one you deleted earlier in this browser. Use **Reset servers** to bring back deleted ones.
- **A change I made to an existing server in `servers.json` is ignored.** The browser has a saved copy of that server. Use **Reset servers**, or edit the server in the UI.
- **Network or CORS errors.** The server must allow the page's origin, the methods `POST` and `DELETE`, and the `Authorization`, `Content-Type`, `Mcp-Session-Id` and `MCP-Protocol-Version` request headers. It must also expose `Mcp-Session-Id` in `Access-Control-Expose-Headers`, or sessions won't carry over between requests.
- **Discovery says the `WWW-Authenticate` header is absent, or a 403 doesn't say which scope is needed.** Either the server sent none, or it didn't list `WWW-Authenticate` in `Access-Control-Expose-Headers`, so the browser hides it. Discovery then falls back to the well-known paths, and the step-up button becomes **Choose scopes…**.
- **The server returns 403 or 404 on `MCP-Protocol-Version`, or the preflight fails.** The server doesn't allow that header yet. Add it to `Access-Control-Allow-Headers`.
- **"State mismatch".** The `state` returned by the server didn't match the one MCPlay sent. Start the flow again.
- **Authorization error in the URL.** Check the redirect URI and scopes against what the server allows. The Logs and OAuth debugger views show the exact requests and responses.
- **Token rejected after changing the redirect URI or client name.** A new client is registered automatically in that case. If you pasted a Client ID by hand, it is reused as is, so use the debugger's **Reset** to register a fresh one.
- **The token expired and Connect ran the full OAuth flow.** There is no refresh token, or the server rejected it. Check the token inspector for "no refresh token" and the Logs for the refresh response. Some servers only issue refresh tokens when `offline_access` is requested.
- **A scope I requested is missing from the token.** The server decides what to grant. The inspector lists requested-but-not-granted scopes, and the token response in the Logs shows what came back.

## Limitations

- Refreshing needs the saved client ID and the server's token endpoint. Tokens are not revoked or introspected (RFC 7662), JWT signatures are not verified, and encrypted (JWE) tokens appear as opaque.
- Step-up detects HTTP `403` only, not `isError` tool results.
- Client to server only. Server-initiated messages (notifications, sampling, elicitation) are shown in the log when they arrive on a response stream, but are not acted on.
- No resumable SSE streams (`Last-Event-ID`) and no standalone `GET` stream.
- Plain HTTP transport only. No stdio servers.
- Only the server list can be set from `servers.json`. The redirect URI is set per browser in the OAuth debugger.
