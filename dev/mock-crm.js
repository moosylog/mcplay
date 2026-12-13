// Mock CRM: MCP endpoint + OAuth metadata + token endpoint (client_credentials and the ID-JAG JWT bearer grant), with CORS and test controls.
const http = require('http'); const crypto = require('crypto');
const PORT = 8787, BASE = 'http://localhost:' + PORT;
const st = { secret: 'good-secret', ttl: 600, tokens: new Map(), reqs: [], keys: new Map(), jtis: new Set(), modern: false };
const CLIENTS = ['forecast-bot', 'mcplay-client'], IDP = 'https://idp.example', JWT_BEARER = 'urn:ietf:params:oauth:grant-type:jwt-bearer';
const jagDefaults = () => ({ once: false, refresh: false, echo: false, used: new Set() });
st.jag = jagDefaults();
// ID-JAG checks of draft-ietf-oauth-identity-assertion-authz-grant §4.4.1. The signature is NOT verified: there is no mock IdP.
// Returns { claims } or { error, why }.
function checkJag(jwt, client) {
  const bad = (why, error = 'invalid_grant') => ({ error, why });
  try {
    const [h, c] = jwt.split('.'), dec = x => JSON.parse(Buffer.from(x, 'base64url')), H = dec(h), C = dec(c), now = Date.now() / 1000;
    if (H.typ !== 'oauth-id-jag+jwt') return bad('typ');
    if (!H.alg || H.alg === 'none') return bad('alg');
    const missing = ['iss', 'sub', 'aud', 'client_id', 'jti', 'exp', 'iat'].find(k => C[k] === undefined);
    if (missing) return bad('missing ' + missing);
    if (C.iss !== IDP) return bad('untrusted iss');
    const aud = [].concat(C.aud);
    if (aud.length !== 1 || aud[0] !== BASE) return bad('aud');
    if (C.client_id !== client) return bad('client_id');
    if (!(C.exp > now) || C.iat > now + 60) return bad('exp/iat');
    if (C.resource !== undefined && ![].concat(C.resource).every(r => r === BASE + '/mcp')) return bad('resource');
    if (C.cnf) return bad('cnf');
    if (st.jag.once && st.jag.used.has(C.jti)) return bad('jti replayed');
    if (C.sub === 'unlicensed') return bad('user not licensed', 'access_denied');
    st.jag.used.add(C.jti); return { claims: C };
  } catch { return bad('malformed'); }
}
// private_key_jwt: returns the client id if the assertion verifies, else the reason it failed
function verifyJwt(jwt) {
  try {
    const [h, c, sig] = jwt.split('.'), dec = x => JSON.parse(Buffer.from(x, 'base64url')), H = dec(h), C = dec(c), jwk = st.keys.get(H.kid), now = Date.now() / 1000;
    if (H.alg !== 'ES256') return { why: 'alg' };
    if (!jwk) return { why: 'unknown kid' };
    if (!crypto.verify('sha256', Buffer.from(h + '.' + c), { key: crypto.createPublicKey({ key: jwk, format: 'jwk' }), dsaEncoding: 'ieee-p1363' }, Buffer.from(sig, 'base64url'))) return { why: 'signature' };
    if (C.aud !== BASE) return { why: 'aud' };
    if (!CLIENTS.includes(C.iss) || C.sub !== C.iss) return { why: 'iss/sub' };
    if (!(C.exp > now && C.exp < now + 300)) return { why: 'exp' };
    if (!C.jti || st.jtis.has(C.jti)) return { why: 'jti' };
    st.jtis.add(C.jti); return { id: C.iss };
  } catch { return { why: 'malformed' }; }
}
const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type, Mcp-Session-Id, MCP-Protocol-Version', 'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS', 'Access-Control-Expose-Headers': 'WWW-Authenticate, Mcp-Session-Id' };
const send = (res, code, body, extra = {}) => { res.writeHead(code, { 'Content-Type': 'application/json', ...cors, ...(st.modern && { 'Access-Control-Allow-Headers': cors['Access-Control-Allow-Headers'] + ', Mcp-Method, Mcp-Name' }), ...extra }); res.end(typeof body === 'string' ? body : JSON.stringify(body)); };
http.createServer(async (req, res) => {
  const u = new URL(req.url, BASE); let raw = ''; for await (const c of req) raw += c;
  if (req.method === 'OPTIONS') return send(res, 204, '');
  const p = u.pathname;
  if (p.startsWith('/_ctl')) {
    if (p === '/_ctl/rotate') st.secret = u.searchParams.get('secret');
    if (p === '/_ctl/ttl') st.ttl = +u.searchParams.get('s');
    if (p === '/_ctl/modern') st.modern = u.searchParams.get('on') === '1';
    if (p === '/_ctl/revoke') st.tokens.clear();
    if (p === '/_ctl/key') { const k = JSON.parse(u.searchParams.get('jwk')); st.keys.set(k.kid, k); }
    if (p === '/_ctl/jag') ['once', 'refresh', 'echo'].forEach(k => u.searchParams.has(k) && (st.jag[k] = u.searchParams.get(k) === '1'));
    if (p === '/_ctl/reset') { st.jag = jagDefaults(); st.reqs = []; st.tokens.clear(); st.secret = 'good-secret'; st.ttl = 600; }
    return send(res, 200, { secret: st.secret, ttl: st.ttl, reqs: st.reqs });
  }
  if (p.startsWith('/.well-known/oauth-protected-resource')) return send(res, 200, { resource: BASE + '/mcp', authorization_servers: [BASE], scopes_supported: ['crm:deals.read', 'crm:deals.write', 'crm:admin'] });
  if (p.startsWith('/.well-known/oauth-authorization-server')) return send(res, 200, { issuer: BASE, token_endpoint: BASE + '/token', grant_types_supported: ['client_credentials', JWT_BEARER], authorization_grant_profiles_supported: ['urn:ietf:params:oauth:grant-profile:id-jag'], token_endpoint_auth_methods_supported: ['client_secret_basic', 'client_secret_post'], scopes_supported: ['crm:deals.read', 'crm:deals.write'] });
  if (p === '/token') {
    const f = new URLSearchParams(raw); let id, sec, how;
    const a = req.headers.authorization;
    if (a && /^Basic /i.test(a)) { const [i, ...r] = Buffer.from(a.slice(6), 'base64').toString().split(':'); const dec = v => new URLSearchParams('x=' + v).get('x'); id = dec(i); sec = dec(r.join(':')); how = 'basic'; }
    else if (f.get('client_secret')) { id = f.get('client_id'); sec = f.get('client_secret'); how = 'post'; }
    let why = '';
    if (f.get('client_assertion_type') === 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer') { const v = verifyJwt(f.get('client_assertion')); how = 'jwt'; id = v.id; why = v.why || ''; sec = v.id ? st.secret : null; }
    if (!how && f.get('client_id')) { how = 'none'; id = f.get('client_id'); }
    const authed = CLIENTS.includes(id) && sec === st.secret;
    const rec = { why, how, id, grant: f.get('grant_type'), params: [...f.keys()], resource: f.get('resource'), scope: f.get('scope'), secretInBody: f.has('client_secret'), ok: authed };
    st.reqs.push(rec);
    if (f.get('grant_type') === JWT_BEARER) {
      // §4.4: neither client authentication nor a sender-constrained ID-JAG -> invalid_client
      if (!authed) return send(res, 401, { error: 'invalid_client', error_description: why || 'client authentication required' });
      const assertion = f.get('assertion') || '', v = checkJag(assertion, id);
      if (v.error) { rec.ok = false; rec.why = v.why; return send(res, v.error === 'access_denied' ? 403 : 400, { error: v.error, error_description: v.why + (st.jag.echo ? ' in ' + assertion : '') }); }
      const C = v.claims, granted = (C.scope || '').split(' ').filter(x => ['crm:deals.read', 'crm:deals.write'].includes(x));
      const tok = 'mock_' + crypto.randomBytes(24).toString('hex'); st.tokens.set(tok, { exp: Date.now() + st.ttl * 1000, scope: granted.join(' '), sub: C.sub, client: id });
      return send(res, 200, { access_token: tok, token_type: 'Bearer', expires_in: st.ttl, scope: granted.join(' '), ...(st.jag.refresh ? { refresh_token: 'mockrefresh_should_not_be_here' } : {}) });
    }
    if (f.get('grant_type') !== 'client_credentials') return send(res, 400, { error: 'unsupported_grant_type' });
    if (id !== 'forecast-bot' || sec !== st.secret) return send(res, 401, { error: 'invalid_client', error_description: why || 'bad credentials' }, { 'WWW-Authenticate': 'Basic realm="token"' });
    const allowed = ['crm:deals.read', 'crm:deals.write'], want = (f.get('scope') || '').split(' ').filter(Boolean), granted = want.filter(x => allowed.includes(x));
    if (want.length && !granted.length) return send(res, 400, { error: 'invalid_scope' });
    const tok = 'mock_' + crypto.randomBytes(24).toString('hex'); st.tokens.set(tok, { exp: Date.now() + st.ttl * 1000, scope: granted.join(' ') });
    return send(res, 200, { access_token: tok, token_type: 'Bearer', expires_in: st.ttl, scope: granted.join(' ') });
  }
  if (p === '/mcp') {
    const a = req.headers.authorization || '', tok = a.startsWith('Bearer ') ? st.tokens.get(a.slice(7)) : null;
    if (!tok || tok.exp < Date.now()) return send(res, 401, { error: 'invalid_token' }, { 'WWW-Authenticate': `Bearer resource_metadata="${BASE}/.well-known/oauth-protected-resource", error="invalid_token"` });
    if (req.method !== 'POST') return send(res, 405, '');
    const m = JSON.parse(raw);
    const fail = (status, code, message) => send(res, status, { jsonrpc: '2.0', id: m.id, error: { code, message } });
    if (st.modern) { // 2026-07-28: self-describing requests, no initialize, no session
      if (m.method === 'initialize') return fail(404, -32601, 'Method not found');
      const n = m.params?.name ?? m.params?.uri;
      if (req.headers['mcp-method'] !== m.method || (n != null && req.headers['mcp-name'] !== n) || req.headers['mcp-protocol-version'] !== m.params?._meta?.['io.modelcontextprotocol/protocolVersion']) return fail(400, -32020, 'Header mismatch');
      if (m.method === 'server/discover') return send(res, 200, { jsonrpc: '2.0', id: m.id, result: { resultType: 'complete', supportedVersions: ['2026-07-28'], capabilities: { tools: {} }, _meta: { 'io.modelcontextprotocol/serverInfo': { name: 'mock-crm', version: '2' } } } });
    } else if (m.method === 'server/discover') return fail(400, -32000, 'Server not initialized');
    if (m.method === 'notifications/initialized') return send(res, 202, '');
    let result;
    if (m.method === 'initialize') result = { protocolVersion: m.params.protocolVersion, capabilities: { tools: {} }, serverInfo: { name: 'mock-crm', version: '1' } };
    else if (m.method === 'tools/list') result = { tools: [{ name: 'whoami', description: 'who', inputSchema: { type: 'object', properties: {} } }, { name: 'admin_tool', description: 'needs admin', inputSchema: { type: 'object', properties: {} } }] };
    else if (m.method === 'tools/call') {
      if (m.params.name === 'admin_tool') return send(res, 403, { error: 'insufficient_scope' }, { 'WWW-Authenticate': `Bearer error="insufficient_scope", scope="crm:admin", resource_metadata="${BASE}/.well-known/oauth-protected-resource"` });
      result = { content: [{ type: 'text', text: JSON.stringify(tok.sub ? { user: tok.sub, client: tok.client, scope: tok.scope } : { agent: 'forecast-bot', scope: tok.scope }) }] };
    } else return send(res, 200, { jsonrpc: '2.0', id: m.id, error: { code: -32601, message: 'nope' } });
    return send(res, 200, { jsonrpc: '2.0', id: m.id, result }, st.modern ? {} : { 'Mcp-Session-Id': 'sess1' });
  }
  send(res, 404, { error: 'not_found' });
}).listen(PORT, () => console.log('mock up'));
