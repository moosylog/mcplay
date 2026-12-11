# MCPlay

A single-file, browser-based playground for testing [Model Context Protocol](https://modelcontextprotocol.io) servers. Connect to a remote MCP server over streamable HTTP, browse its tools, resources and prompts, run them, and watch the raw JSON-RPC traffic. It includes a step-by-step OAuth 2.1 + PKCE debugger.

No build step, no dependencies. Everything lives in `mcplay.html`.

## Run it

OAuth redirects need `http(s)`, so don't open the file directly (`file://`). Serve the folder instead:

```bash
npx serve -l 8080 .
```

Then open <[https://moosylog.github.io/mcplay](https://moosylog.github.io/mcplay)>.

## Features

| View | What it does |
| --- | --- |
| **Servers** | Add, edit and delete servers. Connect, disconnect, or reset the saved token. |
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

**Default server.** On first load, MCPlay seeds one server, *CRM Demo*, pointing at `https://crm-mcp-demo.moosylog.workers.dev/mcp` with scopes `crm:read crm:write crm:admin`. Nothing about the user or the token is hardcoded: `clientId` and `token` start empty, and the user identity is decided by your server during authorization. The seed is only used when there is no saved state, so to change it later, edit the server in the UI or clear `mcplay_v1` from localStorage.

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

## Protocol notes

- Transport: JSON-RPC 2.0 over streamable HTTP (`POST` to the endpoint). Both `application/json` and `text/event-stream` responses are handled.
- Sends `initialize` with protocol version `2024-11-05` and client info `mcplay 1.0.0`, then `notifications/initialized`.
- Keeps the `Mcp-Session-Id` header from the server and sends it on later requests.

## Storage and security

Servers, tokens, client IDs and authorization codes are saved in plain text in the browser's localStorage under `mcplay_v1`. Use MCPlay as a development tool, not on a shared machine or with production credentials.

## Troubleshooting

- **"Opened via file://" warning.** Serve the page over http, as above.
- **Network or CORS errors.** The server must allow the page's origin and the `Authorization`, `Content-Type` and `Mcp-Session-Id` request headers. It must also expose `Mcp-Session-Id` in `Access-Control-Expose-Headers`, or sessions won't carry over between requests.
- **"State mismatch".** The `state` returned by the server didn't match the one MCPlay sent. Start the flow again.
- **Authorization error in the URL.** Check the redirect URI and scopes against what the server allows. The Logs and OAuth debugger views show the exact requests and responses.

## Limitations

- No refresh-token flow. When a token expires, reset it and authorize again.
- Client to server only. Server-initiated messages (notifications, sampling, elicitation) are not handled.
- Plain HTTP transport only. No stdio servers.
