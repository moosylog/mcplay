# User via enterprise IdP: paste an ID-JAG, redeem it with the JWT bearer grant. Same setup as test_system_agent.py.
import json, time, uuid, base64, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright
M = 'http://localhost:8787'
def ctl(p): return json.load(urllib.request.urlopen(M + '/_ctl/' + p))
def b64(o): return base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip('=')
def jag(typ='oauth-id-jag+jwt', **over):
    now = int(time.time())
    c = dict(iss='https://idp.example', sub='user-42', email='pat@example.com', aud=M, client_id='mcplay-client', jti=str(uuid.uuid4()),
             iat=now, exp=now + 600, resource=M + '/mcp', scope='crm:deals.read')
    c.update(over)
    return b64({'typ': typ, 'alg': 'RS256', 'kid': 'k1'}) + '.' + b64({k: v for k, v in c.items() if v is not None}) + '.' + (uuid.uuid4().hex * 3)
SERVERS = {"servers": [
    {"id": "idp", "name": "Via IdP", "url": M + "/mcp", "auth": "id_jag", "clientId": "mcplay-client"},
    {"id": "user", "name": "User", "url": M + "/mcp", "auth": "oauth"},
    {"id": "bot", "name": "Bot", "url": M + "/mcp", "auth": "client_credentials", "clientId": "forecast-bot", "scopes": "crm:deals.read crm:deals.write"}]}
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (' | ' + str(info)[:300] if (info != '' and not c) else ''))
def last(): return ctl('state')['reqs'][-1]
def count(): return len(ctl('state')['reqs'])
ctl('reset')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/servers.json', lambda r: r.fulfill(json=SERVERS))
    pg.goto('http://localhost:8080/index.html'); pg.wait_for_selector('.srv')
    card = lambda: pg.locator('.srv:has(b[title="Via IdP"])')
    srv = "S.servers.find(x => x.id === 'idp')"
    check('card: badge and what is missing', 'User via IdP' in card().inner_text() and 'needs a secret' in card().inner_text(), card().inner_text())

    # ---- paste dialog
    card().get_by_role('button', name='Connect', exact=True).click(); pg.wait_for_selector('#ccsec')
    pg.fill('#ccsec', 'good-secret'); pg.click('#ccok'); pg.wait_for_selector('#jag')
    t = pg.inner_text('#dlg'); check('dialog names the expected audience, resource, client_id', M in t and M + '/mcp' in t and 'mcplay-client' in t, t)
    def findings(value):
        pg.fill('#jag', value); return pg.inner_text('#jinfo')
    now = int(time.time())
    for name, value, expect in [
        ('expired', jag(exp=now - 60), 'Expired at'),
        ('wrong aud', jag(aud='https://other.example'), 'Wrong aud'),
        ('aud with two entries', jag(aud=[M, 'https://other.example']), 'Wrong aud'),
        ('aud trailing slash', jag(aud=M + '/'), 'trailing slash'),
        ('wrong resource', jag(resource='https://other.example/mcp'), 'Wrong resource'),
        ('resource trailing slash', jag(resource=M + '/mcp/'), 'trailing slash'),
        ('ID token typ', jag(typ='JWT'), 'not oauth-id-jag+jwt'),
        ('other client_id', jag(client_id='someone-else'), 'MCPlay authenticates as mcplay-client'),
        ('missing jti', jag(jti=None), 'Missing required claim: jti'),
        ('not a JWT', 'hello', 'not a decodable JWT')]:
        out = findings(value); check('warns: ' + name, expect in out and 'anyway' in pg.inner_text('#jok'), out)
    out = findings(jag(resource=None)); check('no resource claim is a note, not a warning', 'No resource claim' in out and pg.inner_text('#jok') == 'Send', out)
    good = jag(); out = findings(good)
    check('good ID-JAG: no problems, claims decoded', 'no problems found' in out and 'user-42' in out and 'oauth-id-jag+jwt' in out, out)
    out = findings(json.dumps({'issued_token_type': 'urn:ietf:params:oauth:token-type:id-jag', 'access_token': good, 'token_type': 'N_A'}))
    check('accepts the whole token exchange response', 'no problems found' in out, out)
    pg.fill('#jag', good); n0 = count(); pg.click('#jok'); pg.wait_for_selector('text=whoami', timeout=8000)
    r = last()
    check('jwt-bearer grant with only grant_type + assertion', count() == n0 + 1 and r['ok'] and r['how'] == 'basic' and r['grant'].endswith(':jwt-bearer') and r['params'] == ['grant_type', 'assertion'], r)

    # ---- storage and logs
    def leaked(text): return any(x in text for x in (good, good.split('.')[1], good.split('.')[2]))
    store = pg.evaluate("JSON.stringify([localStorage, sessionStorage])")
    check('ID-JAG not in localStorage or sessionStorage', not leaked(store))
    logs = pg.evaluate("JSON.stringify(logs)")
    check('ID-JAG masked in Logs', not leaked(logs) and 'ID-JAG (' in logs)
    check('ID-JAG not left in the page after the dialog closed', not leaked(pg.content()))
    check('extension capability declared', 'io.modelcontextprotocol/enterprise-managed-authorization' in logs)
    check('tool call runs as the ID-JAG user', 'user-42' in pg.evaluate("rpc('tools/call', {name: 'whoami', arguments: {}}, false, 'idp').then(r => r.content[0].text)"))
    pg.evaluate("go('token')"); pg.wait_for_selector('text=Principal'); t = pg.inner_text('#view')
    check('inspector: principal, user, IdP, client, no refresh token', all(x in t for x in ('user via enterprise IdP', 'user-42', 'https://idp.example', 'mcplay-client', 'no refresh token', 'client_secret_basic')), t)

    # ---- renewal, replay, refusal
    n0 = count(); ctl('revoke')
    out = pg.evaluate("rpc('tools/call', {name: 'whoami', arguments: {}}, false, 'idp').then(r => r.content[0].text)")
    check('401: held ID-JAG sent again, call retried', 'user-42' in out and count() == n0 + 1, out)
    ctl('jag?once=1&echo=1'); n0 = count(); ctl('revoke')   # the mock forgets used jtis only on reset, so this one is still new once
    pg.evaluate("rpc('tools/list', {}, false, 'idp').catch(e => e.message)")
    ctl('revoke'); pg.evaluate("rpc('tools/list', {}, false, 'idp').catch(e => e.message)")
    check('replayed jti: invalid_grant, marked refused', pg.evaluate("jagBad.idp") == 'invalid_grant' and last()['why'] == 'jti replayed', last())
    n1 = count(); pg.evaluate("rpc('tools/list', {}, false, 'idp').catch(e => e.message)")
    check('a refused ID-JAG is not resent by itself', count() == n1)
    check('an assertion echoed in the error is masked', not leaked(pg.evaluate("JSON.stringify([logs, ccErr])")))
    ctl('jag?once=0&echo=0'); pg.evaluate("disc('idp'); go('servers')")
    card().get_by_role('button', name='Connect', exact=True).click(); pg.wait_for_selector('#jag')
    check('Connect reopens the paste dialog with the reason', 'invalid_grant' in pg.inner_text('#dlg'))
    ctl('jag?refresh=1'); pg.fill('#jag', jag()); pg.click('#jok'); pg.wait_for_selector('text=whoami', timeout=8000)
    check('a refresh_token from the server is ignored and masked', pg.evaluate(srv + ".refresh") == '' and 'mockrefresh_should_not_be_here' not in pg.evaluate("JSON.stringify([logs, localStorage])"))
    ctl('jag?refresh=0')
    for name, value, err in [('expired, sent anyway', jag(exp=now - 60), 'invalid_grant'), ('user not allowed', jag(sub='unlicensed'), 'access_denied')]:
        pg.evaluate("setTimeout(() => pasteJag('idp'))"); pg.wait_for_selector('#jag'); pg.fill('#jag', value); pg.click('#jok'); pg.wait_for_timeout(700)
        check('server refuses: ' + name, pg.evaluate("ccErr.idp?.error") == err, pg.evaluate("ccErr.idp"))

    # ---- client authentication choices
    def send(): 
        pg.evaluate("setTimeout(() => pasteJag('idp'))"); pg.wait_for_selector('#jag'); pg.fill('#jag', jag()); pg.click('#jok'); pg.wait_for_timeout(700); return last()
    pg.evaluate(srv + ".clientAuth = 'post'"); r = send(); check('client_secret_post', r['how'] == 'post' and r['ok'], r)
    pg.evaluate(srv + ".authMethod = 'jwt'")
    jwk = pg.evaluate("makeKey('idp').then(() => store.key.all.idp.jwk)"); ctl('key?jwk=' + urllib.parse.quote(json.dumps(jwk)))
    r = send(); check('private_key_jwt', r['how'] == 'jwt' and r['ok'] and 'client_assertion' in r['params'], r)
    pg.evaluate(srv + ".authMethod = 'none'"); r = send()
    check('no client authentication: client_id sent, server answers invalid_client', r['how'] == 'none' and pg.evaluate("ccErr.idp.error") == 'invalid_client', r)
    pg.evaluate(f"(() => {{ const s = {srv}; s.authMethod = 'secret'; s.clientAuth = 'basic'; delete ccBad.idp; save(); }})()")

    # ---- OAuth debugger
    pg.evaluate("S.active = 'idp'; steps = {}; go('oauth')")
    check('debugger: five steps, no redirect URI', pg.locator('.step').count() == 5 and 'Redirect URI' not in pg.inner_text('#view'))
    ok = [pg.evaluate("runStep(1)"), pg.evaluate("runStep(2)")]
    pg.evaluate("window.p3 = runStep(3); 0"); pg.wait_for_selector('#jag'); pg.fill('#jag', jag()); pg.click('#jok')
    ok += [pg.evaluate("window.p3"), pg.evaluate("runStep(4)"), pg.evaluate("runStep(5)")]
    check('debugger steps 1-5 succeed', ok == [True] * 5, ok)

    # ---- Compare: three identities
    tok = json.load(urllib.request.urlopen(urllib.request.Request(M + '/token', urllib.parse.urlencode({'grant_type': 'client_credentials', 'client_id': 'forecast-bot', 'client_secret': 'good-secret'}).encode())))['access_token']
    pg.evaluate("t => { S.servers.find(x => x.id === 'user').token = t; save(); }", tok)
    pg.evaluate("setSecret('bot', 'good-secret')")
    pg.evaluate("Promise.all(['user', 'bot'].map(i => connect(i, true)))"); pg.wait_for_function("liveIds().length === 3", timeout=8000)
    pg.evaluate("go('compare'); cmpTool = 'whoami'; vCompare()"); t = pg.inner_text('#view')
    check('Compare labels all three identities', all(x in t for x in ('user via enterprise IdP', 'delegated (user)', 'system agent', 'sub user-42')), t)
    pg.click('#cgo'); pg.wait_for_function("document.querySelectorAll('.cmp .col').length === 3", timeout=8000)
    check('Compare runs under all three', 'user-42' in pg.inner_text('#cout') and pg.locator('.cmp .col.bad').count() == 0, pg.inner_text('#cout'))

    # ---- protocol version choice
    def pinned(v): 
        return pg.evaluate(f"(() => {{ disc('idp'); {srv}.protocol = '{v}'; return connect('idp', true).then(ok => ok && live.idp.ver); }})()")
    check('pinned 2025-06-18 on an older server', pinned('2025-06-18') == '2025-06-18')
    check('pinned 2026-07-28 does not fall back', pinned('2026-07-28') is False)
    ctl('modern?on=1')
    check('Auto on a 2026-07-28 server', pinned('') == '2026-07-28')
    check('pinned 2025-11-25 fails on a 2026-07-28 only server', pinned('2025-11-25') is False)
    ctl('modern?on=0'); pinned('')

    # ---- server dialog, forgetting
    pg.evaluate("go('servers'); edit('idp')"); 
    off = lambda: pg.evaluate("document.querySelector('#f option[value=none]').disabled")
    check('dialog: client fields and None offered for id_jag', pg.is_visible('#ccf') and not off())
    pg.select_option('#f [name=auth]', 'client_credentials'); check('dialog: None not offered for a system agent', off())
    pg.select_option('#f [name=auth]', 'id_jag'); pg.fill('#f [name=clientId]', 'other-client'); pg.click('#f button:has-text("Save server")')
    check('client ID change forgets the ID-JAG and token', pg.evaluate("!jags.idp && !" + srv + ".token"))
    pg.evaluate("jags.idp = {jag: 'a.b.c', extra: ''}; edit('idp')"); pg.fill('#f [name=url]', M + '/mcp2'); pg.click('#f button:has-text("Save server")')
    check('URL change forgets the ID-JAG', pg.evaluate("!jags.idp"))
    pg.evaluate("jags.idp = {jag: 'a.b.c', extra: ''}; del('idp')"); check('delete forgets the ID-JAG', pg.evaluate("!jags.idp"))
    pg.evaluate("jags.user = {jag: 'a.b.c', extra: ''}"); pg.once('dialog', lambda d: d.accept()); pg.evaluate("resetServers()"); pg.wait_for_timeout(600)
    check('Reset servers forgets ID-JAGs', pg.evaluate("Object.keys(jags).length") == 0)
    pg.evaluate("jags.idp = {jag: 'a.b.c', extra: ''}"); pg.reload(); pg.wait_for_selector('.srv')
    check('reload forgets the ID-JAG', pg.evaluate("Object.keys(jags).length") == 0)
    check('no page errors', not errs, errs)
    b.close()
print('%d/%d passed' % (sum(res), len(res)))
