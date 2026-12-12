// Mock CRM: MCP endpoint + OAuth metadata + client_credentials token endpoint, with CORS and test controls.
const http = require('http'); const crypto = require('crypto');
const PORT = 8787, BASE = 'http://localhost:' + PORT;
const st = { secret: 'good-secret', ttl: 600, tokens: new Map(), reqs: [], keys: new Map(), jtis: new Set() };
// private_key_jwt: returns the client id if the assertion verifies, else the reason it failed
function verifyJwt(jwt) {
  try {
    const [h, c, sig] = jwt.split('.'), dec = x => JSON.parse(Buffer.from(x, 'base64url')), H = dec(h), C = dec(c), jwk = st.keys.get(H.kid), now = Date.now() / 1000;
    if (H.alg !== 'ES256') return { why: 'alg' };
    if (!jwk) return { why: 'unknown kid' };
    if (!crypto.verify('sha256', Buffer.from(h + '.' + c), { key: crypto.createPublicKey({ key: jwk, format: 'jwk' }), dsaEncoding: 'ieee-p1363' }, Buffer.from(sig, 'base64url'))) return { why: 'signature' };
    if (C.aud !== BASE) return { why: 'aud' };
    if (C.iss !== 'pipeline-bot' || C.sub !== C.iss) return { why: 'iss/sub' };
    if (!(C.exp > now && C.exp < now + 300)) return { why: 'exp' };
    if (!C.jti || st.jtis.has(C.jti)) return { why: 'jti' };
    st.jtis.add(C.jti); return { id: C.iss };
  } catch { return { why: 'malformed' }; }
}
const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type, Mcp-Session-Id, MCP-Protocol-Version', 'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS', 'Access-Control-Expose-Headers': 'WWW-Authenticate, Mcp-Session-Id' };
const send = (res, code, body, extra = {}) => { res.writeHead(code, { 'Content-Type': 'application/json', ...cors, ...extra }); res.end(typeof body === 'string' ? body : JSON.stringify(body)); };
http.createServer(async (req, res) => {
  const u = new URL(req.url, BASE); let raw = ''; for await (const c of req) raw += c;
  if (req.method === 'OPTIONS') return send(res, 204, '');
  const p = u.pathname;
  if (p.startsWith('/_ctl')) {
    if (p === '/_ctl/rotate') st.secret = u.searchParams.get('secret');
    if (p === '/_ctl/ttl') st.ttl = +u.searchParams.get('s');
    if (p === '/_ctl/revoke') st.tokens.clear();
    if (p === '/_ctl/key') { const k = JSON.parse(u.searchParams.get('jwk')); st.keys.set(k.kid, k); }
    if (p === '/_ctl/reset') { st.reqs = []; st.tokens.clear(); st.secret = 'good-secret'; st.ttl = 600; }
    return send(res, 200, { secret: st.secret, ttl: st.ttl, reqs: st.reqs });
  }
  if (p.startsWith('/.well-known/oauth-protected-resource')) return send(res, 200, { resource: BASE + '/mcp', authorization_servers: [BASE], scopes_supported: ['crm:deals.read', 'crm:deals.write', 'crm:admin'] });
  if (p.startsWith('/.well-known/oauth-authorization-server')) return send(res, 200, { issuer: BASE, token_endpoint: BASE + '/token', grant_types_supported: ['client_credentials'], token_endpoint_auth_methods_supported: ['client_secret_basic', 'client_secret_post'], scopes_supported: ['crm:deals.read', 'crm:deals.write'] });
  if (p === '/token') {
    const f = new URLSearchParams(raw); let id, sec, how;
    const a = req.headers.authorization;
    if (a && /^Basic /i.test(a)) { const [i, ...r] = Buffer.from(a.slice(6), 'base64').toString().split(':'); const dec = v => new URLSearchParams('x=' + v).get('x'); id = dec(i); sec = dec(r.join(':')); how = 'basic'; }
    else if (f.get('client_secret')) { id = f.get('client_id'); sec = f.get('client_secret'); how = 'post'; }
    let why = '';
    if (f.get('client_assertion_type') === 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer') { const v = verifyJwt(f.get('client_assertion')); how = 'jwt'; id = v.id; why = v.why || ''; sec = v.id ? st.secret : null; }
    st.reqs.push({ why, how, id, grant: f.get('grant_type'), resource: f.get('resource'), scope: f.get('scope'), secretInBody: f.has('client_secret'), ok: id === 'pipeline-bot' && sec === st.secret });
    if (f.get('grant_type') !== 'client_credentials') return send(res, 400, { error: 'unsupported_grant_type' });
    if (id !== 'pipeline-bot' || sec !== st.secret) return send(res, 401, { error: 'invalid_client', error_description: why || 'bad credentials' }, { 'WWW-Authenticate': 'Basic realm="token"' });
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
    if (m.method === 'notifications/initialized') return send(res, 202, '');
    let result;
    if (m.method === 'initialize') result = { protocolVersion: m.params.protocolVersion, capabilities: { tools: {} }, serverInfo: { name: 'mock-crm', version: '1' } };
    else if (m.method === 'tools/list') result = { tools: [{ name: 'whoami', description: 'who', inputSchema: { type: 'object', properties: {} } }, { name: 'admin_tool', description: 'needs admin', inputSchema: { type: 'object', properties: {} } }] };
    else if (m.method === 'tools/call') {
      if (m.params.name === 'admin_tool') return send(res, 403, { error: 'insufficient_scope' }, { 'WWW-Authenticate': `Bearer error="insufficient_scope", scope="crm:admin", resource_metadata="${BASE}/.well-known/oauth-protected-resource"` });
      result = { content: [{ type: 'text', text: JSON.stringify({ agent: 'pipeline-bot', scope: tok.scope }) }] };
    } else return send(res, 200, { jsonrpc: '2.0', id: m.id, error: { code: -32601, message: 'nope' } });
    return send(res, 200, { jsonrpc: '2.0', id: m.id, result }, { 'Mcp-Session-Id': 'sess1' });
  }
  send(res, 404, { error: 'not_found' });
}).listen(PORT, () => console.log('mock up'));
