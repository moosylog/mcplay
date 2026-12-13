# Prompt for identity phase 3

Attach the latest zip (`mcplay-phase2.zip`) and paste everything below the line.

---

The attached zip is MCPlay after identity phase 2 (2026-07-28 transport, RFC 9207 iss check, ID-JAG with the JWT
bearer grant). Read PHASES.md and README.md first. Do Phase 3 only, then stop.

Goal: verify JWT signatures, so the inspector says whether a token really comes from who it claims.

Before coding:
- Read the current rules: RFC 8725 (JWT best practice), RFC 7517/7518 (JWK, algorithms), RFC 8414 (jwks_uri),
  RFC 9068 (JWT access tokens) and the ID-JAG draft on how to find and validate the IdP's keys. Check for a newer
  draft than -06.
- Tell me briefly what my authorization server and IdP must publish for this to work (jwks_uri, algorithms, kid,
  CORS). That code is separate and not in this zip. MCPlay is a generic tool, not only for the CRM app.

Scope:
- Verify in the Token inspector (JWT access tokens) and in the ID-JAG paste dialog, with WebCrypto, no libraries.
  At least RS256 and ES256.
- Show one of: verified (issuer, kid, alg), failed (reason), not checked (reason). Never show "verified" for alg none,
  an HMAC alg, or a key taken from the token itself (jwk, jku, x5u, x5c headers are ignored).
- The keys must come from a trusted issuer. Access token: the discovered authorization server. ID-JAG: an IdP issuer I
  set on the server entry (new optional field, also in servers.json). Do not fetch from an ID-JAG's iss claim without
  my confirmation.
- If jwks_uri cannot be fetched (CORS), let me paste a JWKS. Keys are public, so caching them is fine.
- A failed signature warns before sending an ID-JAG but does not block it.
- Extend dev/mock-crm.js to sign JWTs and serve a JWKS for a mock authorization server and a mock IdP issuer, add
  dev/test_signatures.py, update README.md, dev/README.md and PHASES.md.

Constraints:
- Keep 2026-07-28 and older protocol versions and the per-server version choice working.
- The ID-JAG stays memory only and masked in Logs.
- All dev/test_*.py must pass (mock on port 8787, static server on 8080).
- No token exchange against an IdP. No CIMD, Tasks, introspection, revocation or DPoP.

When done, write the prompt for the next phase and ship.
