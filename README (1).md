# dev/ — optional test harness (not part of the app)

`mock-crm.js` is a dependency-free Node mock of the CRM: an MCP endpoint (tools `whoami` and `admin_tool`, the latter
always answers `403 insufficient_scope` for `crm:admin`), OAuth metadata and a `client_credentials` token endpoint.
It accepts Basic or POST client authentication (secret `good-secret` for client `forecast-bot`) and `private_key_jwt`
assertions (ES256, `kid` lookup, `aud` = its issuer, one-time `jti`). It sends CORS headers and has test controls:

| Control | Effect |
| --- | --- |
| `/_ctl/rotate?secret=…` | change the accepted secret |
| `/_ctl/ttl?s=…` | token lifetime in seconds |
| `/_ctl/revoke` | forget all issued tokens (next call gets a `401`) |
| `/_ctl/key?jwk=…` | register a public JWK (url-encoded JSON, needs a `kid`) |
| `/_ctl/reset` | clear requests and tokens, restore secret and TTL |
| `/_ctl/state` | current secret, TTL and the log of token requests |

The scripts drive MCPlay in headless Chromium (Playwright for Python). They intercept `servers.json`, so nothing here
touches your real servers.

```bash
node dev/mock-crm.js &                      # port 8787
python3 -m http.server 8080 &               # serve MCPlay from the repo root
python3 dev/test_system_agent.py            # secret mode (41 checks)
python3 dev/test_jwt.py                     # signed key mode (10 checks)
python3 dev/test_compare.py                 # Compare and the scenario grid (11 checks)
```

Setup: `pip install playwright && playwright install chromium`. Each script resets the mock when it starts.

The mock has no CRM tool names: use it for the mechanics, and test the CRM's real authorization by hand (see the manual
test list in the main README).
