# MCPlay

A browser-based playground for testing [Model Context Protocol](https://modelcontextprotocol.io) servers. Connect to a remote MCP server over streamable HTTP, browse its tools, resources and prompts, run them, and watch the raw JSON-RPC traffic. It includes a step-by-step OAuth 2.1 + PKCE debugger.

No build step, no dependencies. The app is a single file, `mcplay.html`. The list of servers lives in `servers.json` next to it, so you can add servers without touching the source.

## Run it

OAuth redirects need `http(s)`, and `servers.json` is loaded with `fetch`, so don't open the file directly (`file://`). Serve the folder instead:

```bash
npx serve -l 8080 .
```

Then open <http://localhost:8080/mcplay.html>. A hosted copy is available at <https://moosylog.github.io/mcplay>.

When you host it, deploy `servers.json` in the same folder as `mcplay.html`.

## Features

| View | What it does |
| --- | --- |
| **Servers** | Add, edit and delete servers. Connect, disconnect, or reset the saved token. **Reset servers** clears everything saved in the browser and reloads `servers.json`. |
| **Tools** | Lists the server's tools, with a filter box. Builds an input form from each tool's `inputSchema` (strings, numbers, booleans, enums, and JSON for objects and arrays). Results show as a table when they are an array of objects, or as syntax-colored JSON, with a **Raw JSON** tab for the full response. |
| **Resources** | Lists resources and reads them with `resources/read`. |
| **Prompts** | Lists prompts, takes their arguments, and calls `prompts/get`. |
| **OAuth debugger** | Runs the OAuth flow one step at a time and shows each response. You can edit the redirect URI, client ID and authorization code by hand. |
| **Logs** | Every JSON-RPC request and response, with timing and a filter. The most recent 150 matching entries are shown. |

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
| `scopes` | No | Space-separated OAuth scopes. |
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
- disconnects the current server,
- reloads `servers.json`, so the list is back to exactly what the file contains.

This is also how you pick up edits you made to existing entries in `servers.json`.

### OAuth flow

1. **Discover metadata.** `GET /.well-known/oauth-authorization-server` on the server's origin. If that fails, it falls back to `/authorize`, `/token` and `/register`.
2. **Register client.** Dynamic client registration as a public client (`token_endpoint_auth_method: none`, `client_name: MCPlay`).
3. **Authorize.** Redirects to the authorization endpoint with PKCE (`S256`), `state` and the configured scopes.
4. **Exchange code.** `POST /token` with the `code_verifier`.
5. **Connect.** `initialize`, then list tools, resources and prompts.

The redirect URI defaults to the page's own URL (`origin + pathname`) and can be changed in the OAuth debugger. It must match what your server allows.

### Resetting the token

- Connected OAuth server: **Disconnect & reset token** disconnects and clears the saved token, pending authorization code and debugger state.
- Disconnected OAuth server with a saved token: **Reset token**.
- **Reset** in the OAuth debugger also clears the client ID and discovered metadata.
- A `401` from the server clears the token automatically.

After a reset, the next **Connect** runs the full OAuth flow again. The client ID is kept (except via the debugger's Reset), but step 2 registers a new client on each run.

These only affect one server. To clear everything, use [Reset servers](#resetting-servers).

## Protocol notes

- Transport: JSON-RPC 2.0 over streamable HTTP (`POST` to the endpoint). Both `application/json` and `text/event-stream` responses are handled.
- Sends `initialize` with protocol version `2024-11-05` and client info `mcplay 1.0.0`, then `notifications/initialized`.
- Keeps the `Mcp-Session-Id` header from the server and sends it on later requests.

## Storage and security

Servers, tokens, client IDs and authorization codes are saved in plain text in the browser's localStorage, under `mcplay_v1` (state) and `mcplay_pending` (an in-progress OAuth authorization). **Reset servers** removes both. Use MCPlay as a development tool, not on a shared machine or with production credentials.

`servers.json` is a static file that anyone who can open the page can also download. Put only non-secret settings in it. Don't commit tokens or client secrets there; enter them in the UI instead, where they stay in that browser.

## Troubleshooting

- **"Opened via file://" warning.** Serve the page over http, as above. `servers.json` can't be loaded from `file://` either.
- **"Could not load servers.json".** The file is missing, isn't next to `mcplay.html`, or isn't valid JSON. MCPlay still works with servers saved in the browser, and you can add servers by hand. The top-level value must be an object with a `servers` array (a bare array also works).
- **A server I added to `servers.json` doesn't show up.** Check that it has a `url`, and that its `id` (or the id made from its `name`) isn't one you deleted earlier in this browser. Use **Reset servers** to bring back deleted ones.
- **A change I made to an existing server in `servers.json` is ignored.** The browser has a saved copy of that server. Use **Reset servers**, or edit the server in the UI.
- **Network or CORS errors.** The server must allow the page's origin and the `Authorization`, `Content-Type` and `Mcp-Session-Id` request headers. It must also expose `Mcp-Session-Id` in `Access-Control-Expose-Headers`, or sessions won't carry over between requests.
- **"State mismatch".** The `state` returned by the server didn't match the one MCPlay sent. Start the flow again.
- **Authorization error in the URL.** Check the redirect URI and scopes against what the server allows. The Logs and OAuth debugger views show the exact requests and responses.

## Limitations

- No refresh-token flow. When a token expires, reset it and authorize again.
- Client to server only. Server-initiated messages (notifications, sampling, elicitation) are not handled.
- Plain HTTP transport only. No stdio servers.
- Only the server list can be set from `servers.json`. The redirect URI is set per browser in the OAuth debugger.
