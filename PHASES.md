# System agents in MCPlay: phases and handoff

Source: the plan "System agents for the CRM demo and MCPlay" (Dec 12, 2026), MCPlay section. Reference implementation
for comparison: https://github.com/MCPJam/inspector (client_credentials modes in `sdk/src/oauth/browser-auth.ts`,
`authorization-plan.ts`, and the trace redaction policy in `state-machines/trace-redaction.ts`).

Scope: only `index.html`, `servers.json` and `README.md` change. The CRM server and admin UI (plan phases 0 to 2) are
separate work. MCPlay was tested against the mock in `dev/`, not against the real CRM.

Last updated: Dec 13, 2026, after identity phase 2 (end of this file). The system-agent phases 1 to 4 are all done. Next: identity phase 3, prompt in `NEXT_PHASE_PROMPT.md`.

## Status

| Phase | Plan steps | What | Status |
| --- | --- | --- | --- |
| 1 | 1, 2, 3 | Secret mode end to end: storage, token acquisition, screens, log masking, servers.json | **Done, 41/41 checks pass against the mock** |
| 2 | 4 | Compare: principal labels and a scenario grid across identities | **Done, 11/11 checks pass against the mock** (`dev/test_compare.py`, added in phase 4) |
| 3 | 5 | JWT mode (`private_key_jwt`) | **Done, 10/10 checks pass against the mock** (phase 1's 41/41 still pass) |
| 4 | 6 | Final README pass, demo script and the manual test list | **Done** (README only; `index.html` and `servers.json` untouched) |

## Phase 1: what was built

- `AUTH.client_credentials` entry (the code already had an `AUTH` registry, see "Plan vs code" below).
- `store.secret` (sessionStorage, key `mcplay_cc_<id>`), with `getSecret`, `setSecret`, `forgetSecret`. `store.clearAll()` clears it.
- `ccToken(s, why)`: single-flight via `refreshing[s.id]`; discovers metadata if needed; `grant_type=client_credentials` with `resource` and `scope`; `client_secret_basic` (form-encoded, then Base64) or `client_secret_post`; logs with the secret masked and the access token shortened; stores through `storeTokens(s, d, 'client_credentials')`.
- `ccBad[id]` / `ccErr[id]` (memory only): after `invalid_client` or 401 stop retrying, `Connect all` skips the server, and the next Connect re-prompts. `ccMsg(s)` gives the reason.
- Credentials dialog `askCreds`, `applyCreds`, card menu **Change secret…** and **Forget secret**, `setClientId`, `doCC` (new token), `ccStepUp` (403 insufficient_scope).
- Server dialog gets Client ID and Client authentication fields (shown only for this mode); changing URL, auth mode or client ID forgets the secret and token.
- `clean()` accepts `authMethod` (`secret`/`jwt`) and `clientAuth` (`basic`/`post`).
- `discover()` warns (never fails) when `grant_types_supported` or `token_endpoint_auth_methods_supported` lack what was chosen, and skips the PKCE warning for this mode.
- OAuth debugger shows `CC_STEPS` (4 steps) and runs them through `runCC`; no redirect URI or authorization code fields.
- Token inspector: Principal card, **Get new token**, no-refresh-token note. `challengeBar` has system-agent actions.
- `maskTok` now hides `Basic` credentials entirely.
- `servers.json`: CRM scopes replaced, `crm-forecast-bot` entry added.

## Plan vs code (differences to know about)

1. The plan's function table (`ensureFresh`, `rpc`, `authFailed`, `start`, `connectAll`, `connect`) describes an older layout. The current code routes these through hooks on `AUTH`, so the same behaviour landed as: `prepare` (renew before a call), `onUnauthorized` (one retry after a 401), `tracksChallenge`, `start`, `canAutoConnect`, `rejectedMsg` (now allowed to be a function). `rpc`, `connectAll` and `ensureFresh` were not edited. Only `storeTokens`, `connect` (the rejected-message line), `discover`, `del`, `resetServers`, `resetAuth` and `runStep` changed.
2. `dup()` was not changed: a copy gets a new id, so it has no secret, and its client ID is already cleared.
3. Addition not in the plan: after `invalid_client` the next Connect re-prompts instead of silently reusing the wrong secret.
4. Addition not in the plan: **Change secret…** in the card menu (needed for the "regenerate the secret" demo step).
5. `servers.json` scopes. The plan says to replace the CRM entry's `crm:read crm:write crm:admin` but does not give the replacement for the delegated entry. I used `crm:deals.read crm:deals.write`, the two scopes the plan itself names. **Check these against the CRM's real `scopes_supported`** (the scope picker lists "advertised" scopes). Note this removes `crm:admin` from the delegated entry, which the earlier step-up demo used; you can still add it in the picker.
6. `authMethod: "jwt"` is now implemented (phase 3).

## Phase 2: Compare (plan step 4), built

- `principal(id)` / `idHead(id)`: `delegated (user)` or `system agent` plus client ID, in the tool-list table, checkboxes, result columns and grid.
- Scenario grid: `scenarios()` = presets (`SCEN`, from optional `scenarios` in `servers.json`) plus user ones added with **Add to grid** (`localStorage` key `LS + '_scen'`, cleared by `store.clearAll()`).
- `runGrid` calls sequentially; `runCall` and `outliers` are shared with the single run. Tools an identity does not list are still called and marked **not listed**.
- Choice made without confirmation: scenarios are user-defined because the CRM tool names are unknown. The only preset is `whoami_permissions`.

To do:
- ~~Test it.~~ Done in phase 4: `dev/test_compare.py` covers the single run, Add to grid, the grid (preset and user rows, `not listed`, differing cells) and Reset servers clearing scenarios. The mock has no `whoami_permissions`, so the preset shows `not listed` there, as expected.
- With the real CRM tool names, add presets to `servers.json`: list deals, update a stage, delete, read a confidential note.

## Phase 3: JWT mode (plan step 5), built

- Section "signed key" in `index.html`: `isJwt`, `hasCred`, `authName`, `makeKey` (generate or import), `assertion`, `askKey` (dialog with public JWK, copy, replace, import), `setOver`, `idb`.
- `store.key`: IndexedDB `mcplay_keys`, one record per server id `{privateKey, kid, jwk}`, private key non-extractable; `store.key.all` is the in-memory copy, loaded at boot.
- `ccToken` sends `client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer`, `client_assertion`, `resource`, `scope`; no `client_id` parameter.
- Assertion: header `typ=client-authentication+jwt`, `alg=ES256`, `kid`; claims `iss`=`sub`=client ID, `aud`=issuer (a single string), `iat`, `exp`=+60 s, `jti`.
- `discover()` fails in this mode if the metadata `issuer` differs from the authorization server asked for.
- Debugger: public key in step 2, decoded assertion in step 3, claim overrides (memory only, debugger runs only; a rejection with overrides does not mark the credentials bad).
- Server dialog **Credential** switch, card and Principal labels. Mock verifies assertions (`/_ctl/key` registers a public key); new `dev/test_jwt.py`.

Checked: RFC 10070 is published (Nov 2026) and requires the issuer as the sole `aud`, so the plan's rule is confirmed: https://www.rfc-editor.org/rfc/rfc10070. The assertion type value matches the MCP extension page.

Differences from the plan: a client ID change keeps the key (the public key is often registered before the ID is known). The key is deleted with the server, on URL change, on auth mode change and by Reset servers.

Open:
- The real CRM must accept ES256, look up `kid`, and expect `aud` = its issuer.
- Not tested: the Copy and Replace buttons, the Credential switch in the server dialog, key deletion paths.
- The MCP extension page says clients declare `io.modelcontextprotocol/oauth-client-credentials` in their capabilities. MCPlay does not (either mode). Decide whether to add it.

## Phase 4: README, demo script and manual test list (plan step 6), built

Only `README.md`, `dev/README.md`, `dev/test_compare.py` and this file changed.

- README: new **Demo script: user vs system agent** (12 steps, between "Tokens, scopes and step-up" and "Protocol notes") and **Testing** (a 13 row manual test list that says which `dev/` script covers each row, plus how to run the scripts), before "Code layout".
- README final pass: intro mentions system agents; `scenarios` documented in the `servers.json` section; Reset servers and Storage sections now list secrets, signing keys (IndexedDB `mcplay_keys`) and Compare scenarios (`mcplay_v1_scen`); troubleshooting entries for signed keys and Compare; limitations (no `io.modelcontextprotocol/oauth-client-credentials` capability, no vault, sequential grid); code layout lists the two new sections. A stray blank line that split the troubleshooting list was removed.
- `dev/README.md` rewritten: what the mock does now (JWT verification, `/_ctl/key`), the control table, the three scripts.
- `dev/test_compare.py` (11 checks), run together with the other two scripts: 41/41, 10/10, 11/11.

Open (not done, needs a decision or the real CRM):
- **The demo script uses placeholders** for the CRM's user names and tool names (only `whoami_permissions` is a real preset). Fill them in, and add presets to `servers.json` once the tool names are known.
- Check the delegated entry's scopes (`crm:deals.read crm:deals.write`) against the CRM's `scopes_supported` (phase 1 note 5).
- The CRM must accept ES256 assertions, look up `kid` and expect `aud` = its issuer (phase 3).
- Manual test rows 4 (delete and auth mode change), 5 (removal cases), 8 (user step-up), 11, 12 and 13 have no automated check.
- Decide whether MCPlay should declare `io.modelcontextprotocol/oauth-client-credentials` in `initialize` (README lists it under Limitations).

## How to resume

Upload the latest zip (this file is also inside it) and say which phase to do; for identity phases use `NEXT_PHASE_PROMPT.md`. `index.html` is one file; sections are labelled `/* ---------- ... ---------- */`. The new section is "client credentials (system agents)", right after the `AUTH` block.

## 2026-07-28 and identity work (separate numbering from the system-agent phases above)

| Phase | What | Status |
| --- | --- | --- |
| 1 | 2026-07-28 transport with fallback (`handshake()`), RFC 9207 `iss` check | **Shipped Dec 13, 2026.** Mock only (`dev/test_modern.py`); not tested against the real CRM |
| 2 | JWT bearer grant: paste an ID-JAG, send it, inspect the token | **Done Dec 13, 2026**, 49/49 against the mock; not tested against the real CRM or a real IdP |
| 3 | JWT signature verification in the inspector | Not started |

Known 2026-07-28 gaps: see the protocol notes in `README.md`.

### Identity phase 2: what was built

- Checked against the Enterprise-Managed Authorization extension (revision 2026-07-28, stable) and ID-JAG draft **-06** (31 Oct 2026; the extension links -04). Server requirements are in the README.
- `AUTH.id_jag`, section "user via enterprise IdP (ID-JAG)": `jags` / `jagBad` (memory only), `jagChecks`, `askJag`, `jagReady`, `pasteJag`, `scrub`.
- `ccToken` now handles both grants and shares client authentication (`basic`, `post`, `private_key_jwt`, plus `none` for this mode).
- `discover()`: for this mode an issuer mismatch is fatal (draft §9.5); warns if the jwt-bearer grant or the id-jag profile is not advertised; remembers the metadata `resource` as `prmResource`.
- Extension capability declared for this mode only.
- **Added beyond the scope list:** `protocol` per server (pin an MCP version), extra token request parameters, `none` client authentication, a third CRM entry in `servers.json` (`crm-enterprise-user`, no client ID yet).
- Fixed in passing: **Get new token** in the inspector was disabled for signed-key system agents.
- `dev/mock-crm.js` has the grant (no signature check); new `dev/test_id_jag.py`.

Open:
- The CRM does not accept this grant yet. Add MCPlay's client ID to the `crm-enterprise-user` entry (or type it on Connect).
- Choices to confirm: warnings never block sending; a held, unexpired ID-JAG is re-sent to renew a token; Logs keep non-personal claims (no `sub`, no `email`).
- DPoP-bound ID-JAGs (`jwt-dpop` grant) and mTLS binding are not supported.
