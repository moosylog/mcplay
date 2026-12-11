# MCPlay

A browser-based playground for testing [Model Context Protocol](https://modelcontextprotocol.io) servers. Connect to a remote MCP server over streamable HTTP, browse its tools, resources and prompts, run them, and watch the raw JSON-RPC traffic. It includes a step-by-step OAuth 2.1 + PKCE debugger that follows the MCP authorization discovery flow.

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
| **Servers** | Add, edit and delete servers. Connect, disconnect, or reset the saved token. **Add identity** copies a server so you can authorize it with different scopes or a different client name. **Reset servers** clears everything saved in the browser and reloads `servers.json`. |
| **Tools** | Lists the server's tools, with a filter box. Builds an input form from each tool's `inputSchema` (strings, numbers, booleans, enums, and JSON for objects and arrays). Results show as a table when they are an array of objects, or as syntax-colored JSON, with a **Raw JSON** tab for the full response. |
| **Resources** | Lists resources and reads them with `resources/read`. |
| **Prompts** | Lists prompts, takes their arguments, and calls `prompts/get`. |
| **Compare** | Runs the same tool call under several connected identities and shows where the results differ. |
| **OAuth debugger** | Runs the OAuth flow one step at a time and shows each response. You can edit the redirect URI, client ID and authorization code by hand. |
| **Logs** | Every request and response, with timing and a filter. Requests show the method, URL, headers and body, so you can see the `Authorization`, `Mcp-Session-Id` and `MCP-Protocol-Version` headers that were actually sent. The access token is shortened in the log (prefix, suffix and length). SSE events appear as they arrive. The most recent 150 matching entries are shown. |

## Servers and authentication

Each server has a name, an MCP endpoint URL, an auth mode and (for OAuth) a scope string.

| Auth mode | Behaviour |
| --- | --- |
| `oauth` | Runs the OAuth flow below and sends the resulting access token as a bearer token. |
| `bearer` | Sends the token you paste into the server's edit dialog. |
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
      "scopes": "crm:read crm:write crm:admin"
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
| `scopes` | No | Space-separated OAuth scopes. If empty, the `scope` from the server's `WWW-Authenticate` challenge is used when it has one. |
| `clientName` | No | Name sent at client registration. Defaults to `MCPlay`. |
| `clientId`, `token` | No | Leave these empty. See [Storage and security](#storage-and-security). |

Nothing about the user or the token is hardcoded: the user identity is decided by your server during authorization. Keep `id` stable once people have used a server, because the id is what links a server to its saved state in the browser.

### How saved changes interact with `servers.json`

Changes you make in the UI (adding, editing or deleting servers, tokens, client IDs) are saved in the browser's localStorage. On each load MCPlay combines the two sources:

- **A server already saved in the browser wins** over its entry in `servers.json`. If you change the URL of an existing server in the JSON, browsers that have already saved it keep the old one until they use **Reset servers**.
- **New entries in `servers.json` are added** on the next load, including for browsers that already have saved state.
- **Servers deleted in the UI stay deleted**, even though they are still in `servers.json`.
- **Servers added in the UI** exist only in that browser.

### Resetting servers

**Reset servers** (top of the Servers view) asks for confirmation, then:

- clears everything MCPlay saved in the browser: added and edited servers, deleted-server markers, tokens, client IDs, OAuth state and the custom redirect URI,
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
2. **Register client.** Dynamic client registration as a public client (`token_endpoint_auth_method: none`, `client_name` from the server's client name, default `MCPlay`). A saved client ID is reused instead of registering again, unless the registration endpoint, redirect URI or client name has changed.
3. **Authorize.** Redirects to the authorization endpoint with PKCE (`S256`), `state`, the configured scopes, and `resource` (RFC 8707) set to the MCP server's URL, so the token is bound to that server.
4. **Exchange code.** `POST /token` with the `code_verifier` and the same `resource`.
5. **Connect.** `initialize`, then list tools, resources and prompts.

The redirect URI defaults to the page's own URL (`origin + pathname`) and can be changed in the OAuth debugger. It must match what your server allows.

### Resetting the token

- Connected OAuth server: **Disconnect & reset token** ends the session, disconnects, and clears the saved token, pending authorization code and debugger state.
- Disconnected OAuth server with a saved token: **Reset token**.
- **Reset** in the OAuth debugger also clears the client ID, discovered metadata and resource.
- A `401` from the server clears the token automatically.

After a reset, the next **Connect** runs the full OAuth flow again. The saved client ID is reused, so the server's registration list does not grow on every run. Only **Reset** in the debugger (or changing the server URL) forgets it.

These only affect one server. To clear everything, use [Reset servers](#resetting-servers).

## Protocol notes

- Transport: JSON-RPC 2.0 over streamable HTTP (`POST` to the endpoint). Both `application/json` and `text/event-stream` responses are handled. SSE responses are read as a stream, and each event is logged as it arrives.
- Version negotiation: `initialize` offers `2025-11-25` and client info `mcplay 1.1.0`. MCPlay accepts the server's answer if it is one of `2025-11-25`, `2025-06-18`, `2025-03-26` or `2024-11-05`, and otherwise stops with an error. The list is the `PROTO` constant in `index.html`.
- Sends the negotiated version as the `MCP-Protocol-Version` header on every request after `initialize`.
- Keeps the `Mcp-Session-Id` header from the server and sends it on later requests.
- Disconnecting ends the session with a `DELETE` to the endpoint. A `405` is logged and treated as fine, since servers may refuse client-initiated termination. Reloading the page does not send one.

## Storage and security

Servers, tokens, client IDs and authorization codes are saved in plain text in the browser's localStorage, under `mcplay_v1` (state) and `mcplay_pending` (an in-progress OAuth authorization). **Reset servers** removes both. Use MCPlay as a development tool, not on a shared machine or with production credentials.

`servers.json` is a static file that anyone who can open the page can also download. Put only non-secret settings in it. Don't commit tokens or client secrets there; enter them in the UI instead, where they stay in that browser.

## Troubleshooting

- **"Opened via file://" warning.** Serve the page over http, as above. `servers.json` can't be loaded from `file://` either.
- **"Could not load servers.json".** The file is missing, isn't next to `index.html`, or isn't valid JSON. MCPlay still works with servers saved in the browser, and you can add servers by hand. The top-level value must be an object with a `servers` array (a bare array also works).
- **A server I added to `servers.json` doesn't show up.** Check that it has a `url`, and that its `id` (or the id made from its `name`) isn't one you deleted earlier in this browser. Use **Reset servers** to bring back deleted ones.
- **A change I made to an existing server in `servers.json` is ignored.** The browser has a saved copy of that server. Use **Reset servers**, or edit the server in the UI.
- **Network or CORS errors.** The server must allow the page's origin, the methods `POST` and `DELETE`, and the `Authorization`, `Content-Type`, `Mcp-Session-Id` and `MCP-Protocol-Version` request headers. It must also expose `Mcp-Session-Id` in `Access-Control-Expose-Headers`, or sessions won't carry over between requests.
- **Discovery says the `WWW-Authenticate` header is absent.** Either the server sent none, or it didn't list `WWW-Authenticate` in `Access-Control-Expose-Headers`, so the browser hides it. Discovery then falls back to the well-known paths.
- **The server returns 403 or 404 on `MCP-Protocol-Version`, or the preflight fails.** The server doesn't allow that header yet. Add it to `Access-Control-Allow-Headers`.
- **"State mismatch".** The `state` returned by the server didn't match the one MCPlay sent. Start the flow again.
- **Authorization error in the URL.** Check the redirect URI and scopes against what the server allows. The Logs and OAuth debugger views show the exact requests and responses.
- **Token rejected after changing the redirect URI or client name.** A new client is registered automatically in that case. If you pasted a Client ID by hand, it is reused as is, so use the debugger's **Reset** to register a fresh one.

## Limitations

- No refresh-token flow. When a token expires, reset it and authorize again.
- Client to server only. Server-initiated messages (notifications, sampling, elicitation) are shown in the log when they arrive on a response stream, but are not acted on.
- No resumable SSE streams (`Last-Event-ID`) and no standalone `GET` stream.
- Plain HTTP transport only. No stdio servers.
- Only the server list can be set from `servers.json`. The redirect URI is set per browser in the OAuth debugger.
