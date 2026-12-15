# Phase 3 check. Same setup as test_system_agent.py: mock on 8787, repo served on 8080.
import json, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright
M='http://localhost:8787'
def ctl(p): return json.load(urllib.request.urlopen(M+'/_ctl/'+p))
SERVERS={"servers":[{"id":"bot","name":"Bot","url":M+"/mcp","auth":"client_credentials","authMethod":"jwt","clientId":"forecast-bot","scopes":"crm:deals.read"}]}
res=[]
def check(n,c): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n)
ctl('reset')
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/servers.json', lambda r: r.fulfill(json=SERVERS))
    pg.goto('http://localhost:8080/index.html'); pg.wait_for_selector('.srv')
    pg.get_by_role('button', name='Connect', exact=True).click(); pg.click('#kgen'); pg.wait_for_selector('#kcopy')
    jwk=pg.evaluate("store.key.all.bot.jwk"); check('public JWK has no private part', 'd' not in jwk)
    ctl('key?jwk='+urllib.parse.quote(json.dumps(jwk))); pg.click('#ccok'); pg.wait_for_selector('text=whoami', timeout=5000)
    check('connected with a signed assertion', ctl('state')['reqs'][-1]['how']=='jwt' and ctl('state')['reqs'][-1]['ok'])
    check('private key not extractable', pg.evaluate("store.key.all.bot.privateKey.extractable") is False)
    pg.reload(); pg.wait_for_selector('#view >*');  # a reload now reopens the last view (deep links)
    check('key survives reload', pg.evaluate("!!store.key.all.bot"))
    pg.evaluate("S.active='bot'; save(); go('oauth'); setOver('{\"aud\":\"https://wrong.example\"}')")
    check('wrong aud override fails', pg.evaluate("runStep(3)") is False and ctl('state')['reqs'][-1]['why']=='aud')
    pg.evaluate("setOver('{\"jti\":\"same\"}')"); a=pg.evaluate("runStep(3)"); c=pg.evaluate("runStep(3)")
    check('reused jti is rejected', a and not c and ctl('state')['reqs'][-1]['why']=='jti')
    pg.evaluate("setOver('')"); check('clean run succeeds', pg.evaluate("runStep(3)"))
    priv=pg.evaluate("crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},true,['sign','verify']).then(k=>crypto.subtle.exportKey('jwk',k.privateKey))")
    pg.evaluate("t => makeKey('bot', t)", json.dumps(priv)); check('JWK import stored', pg.evaluate("store.key.all.bot.jwk.x")==priv['x'])
    check('private d not in web storage', priv['d'] not in pg.evaluate("JSON.stringify([localStorage,sessionStorage])"))
    check('no page errors', not errs)
    b.close()
print('%d/%d passed'%(sum(res),len(res)))
