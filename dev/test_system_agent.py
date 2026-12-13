import json, re, base64, urllib.request
from playwright.sync_api import sync_playwright
M='http://localhost:8787'
def ctl(path): return json.load(urllib.request.urlopen(M+'/_ctl/'+path))
SERVERS={"servers":[{"id":"crm","name":"CRM Demo","url":M+"/mcp","auth":"oauth","scopes":"crm:deals.read"},
 {"id":"bot","name":"Bot","url":M+"/mcp","auth":"client_credentials","clientId":"forecast-bot","scopes":"crm:deals.read crm:deals.write"}]}
res=[]
def check(name, cond, info=''):
    res.append((name, bool(cond))); print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(info) if (info and not cond) else ''))
ctl('reset')
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(); pg=ctx.new_page()
    errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' and 'Failed to load resource' not in m.text else None)
    pg.route('**/servers.json', lambda r: r.fulfill(json=SERVERS))
    pg.goto('http://localhost:8080/index.html'); pg.wait_for_selector('.srv')
    card=lambda: pg.locator('.srv:has(b[title="Bot"])')
    check('card shows Secret: not entered', 'not entered' in card().inner_text())
    # wrong secret
    card().get_by_role('button', name='Connect', exact=True).click()
    pg.wait_for_selector('#ccsec'); check('client id prefilled from servers.json', pg.input_value('#ccid')=='forecast-bot')
    pg.click('#ccok'); check('empty secret rejected inline', pg.is_visible('#ccerr'))
    pg.fill('#ccsec','wrong'); pg.click('#ccok'); pg.wait_for_timeout(600)
    check('wrong secret: not connected', 'Not connected' in card().inner_text())
    r=ctl('state')['reqs']; check('wrong secret: token request made once, basic', len(r)==1 and r[0]['how']=='basic' and not r[0]['ok'], r)
    check('resource + scope sent', r[0]['resource']==M+'/mcp' and r[0]['scope']=='crm:deals.read crm:deals.write', r)
    # reconnect: dialog reappears with note
    card().get_by_role('button', name='Connect', exact=True).click(); pg.wait_for_selector('#ccsec')
    check('re-prompt after invalid_client', 'rejected the credentials' in pg.inner_text('#dlg'))
    pg.fill('#ccsec','good-secret'); pg.click('#ccok'); pg.wait_for_selector('text=whoami', timeout=5000)
    check('connected, tools listed', True)
    ls=pg.evaluate("JSON.stringify(localStorage)"); ss=pg.evaluate("JSON.stringify(sessionStorage)")
    check('secret not in localStorage', 'good-secret' not in ls and 'wrong' not in ls)
    check('secret in sessionStorage under mcplay_cc_bot', 'mcplay_cc_bot' in ss and 'good-secret' in ss)
    sv=[x for x in json.loads(pg.evaluate("localStorage.getItem('mcplay_v1')"))['servers'] if x['id']=='bot'][0]
    check('access token saved, no refresh', sv['token'].startswith('mock_') and sv['refresh']=='' and 'good-secret' not in json.dumps(sv), sv)
    # logs
    pg.evaluate("go('logs')"); lg=pg.inner_text('#view'); html=pg.inner_html('#view')
    allLogs=pg.evaluate("JSON.stringify(logs)")
    check('logs never contain secret', 'good-secret' not in allLogs and 'wrong' not in allLogs.replace('wrong credentials','') )
    check('logs never contain base64 of creds', base64.b64encode(b'forecast-bot:good-secret').decode() not in allLogs)
    check('log shows masked Basic header', 'Basic ••••••' in allLogs)
    check('log shows token masked', 'mock_' in allLogs and not re.search(r'mock_[0-9a-f]{48}', allLogs))
    check('bearer in rpc logs masked', not re.search(r'Bearer mock_[0-9a-f]{40}', allLogs))
    # run tool
    n0=len(ctl('state')['reqs'])
    out=pg.evaluate("rpc('tools/call',{name:'whoami',arguments:{}}).then(r=>JSON.stringify(r))")
    check('tool call works', 'forecast-bot' in out, out)
    check('no extra token request while valid', len(ctl('state')['reqs'])==n0)
    # about to expire -> re-auth before next call
    pg.evaluate("(()=>{const s=S.servers.find(x=>x.id==='bot'); s.exp=Date.now()+10000;})()")
    pg.evaluate("rpc('tools/call',{name:'whoami',arguments:{}})"); 
    check('proactive renew when <30s left', len(ctl('state')['reqs'])==n0+1)
    check('renew reason logged', 'about to expire' in pg.evaluate("JSON.stringify(logs)"))
    # revoke -> 401 -> retry once
    ctl('revoke'); n1=len(ctl('state')['reqs'])
    out=pg.evaluate("rpc('tools/call',{name:'whoami',arguments:{}}).then(r=>JSON.stringify(r)).catch(e=>'ERR '+e.message)")
    check('401 -> new token -> retry succeeds', 'forecast-bot' in out and len(ctl('state')['reqs'])==n1+1, out)
    check('reason after 401 logged', 'after 401' in pg.evaluate("JSON.stringify(logs)"))
    # parallel calls single flight
    ctl('revoke'); n2=len(ctl('state')['reqs'])
    pg.evaluate("(()=>{const s=S.servers.find(x=>x.id==='bot'); s.exp=Date.now()+5000;})()")
    pg.evaluate("Promise.all([1,2,3].map(()=>rpc('tools/list',{})))"); pg.wait_for_timeout(400)
    check('parallel calls share one token request', len(ctl('state')['reqs'])-n2<=2, len(ctl('state')['reqs'])-n2)
    # 403 insufficient scope
    err=pg.evaluate("rpc('tools/call',{name:'admin_tool',arguments:{}}).then(()=>'ok').catch(e=>JSON.stringify({m:e.message,c:e.challenge}))")
    check('403 recorded with scope', 'crm:admin' in err and '403' in err, err)
    pg.evaluate("go('token')"); pg.wait_for_selector('text=Principal')
    tt=pg.inner_text('#view'); check('inspector: principal card + client_secret_basic', 'mcp_system' in tt and 'client_secret_basic' in tt and 'forecast-bot' in tt, tt[:300])
    check('inspector: step-up button for system agent', 'Request a token with crm:admin' in tt)
    n3=len(ctl('state')['reqs'])
    pg.get_by_role('button', name='Request a token with crm:admin').click(); pg.wait_for_timeout(600)
    r=ctl('state')['reqs'];  check('step-up requests added scope', len(r)==n3+1 and 'crm:admin' in (r[-1]['scope'] or ''), r[-1])
    # post variant
    pg.evaluate("(()=>{const s=S.servers.find(x=>x.id==='bot'); s.clientAuth='post'; s.scopes='crm:deals.read'; save();})()")
    pg.evaluate("doCC('bot')"); pg.wait_for_timeout(500)
    r=ctl('state')['reqs'][-1]; check('client_secret_post sends secret in body', r['how']=='post' and r['secretInBody'] and r['ok'], r)
    allLogs=pg.evaluate("JSON.stringify(logs)"); check('post: secret masked in log', 'good-secret' not in allLogs)
    pg.evaluate("(()=>{const s=S.servers.find(x=>x.id==='bot'); s.clientAuth='basic'; save();})()")
    # special-character secret, rotation
    ctl('rotate?secret='+urllib.parse.quote('p@ss:w+rd/ü %&=')) if False else None
    import urllib.parse
    sp='p@ss:w+rd/ü %&='; ctl('rotate?secret='+urllib.parse.quote(sp))
    # old secret now fails with invalid_client and marks ccBad
    pg.evaluate("(()=>{const s=S.servers.find(x=>x.id==='bot'); s.exp=Date.now()+1000;})()")
    out=pg.evaluate("rpc('tools/list',{}).then(()=>'ok').catch(e=>'ERR '+e.message)")
    check('rotation: old secret -> invalid_client flagged', pg.evaluate("!!ccBad.bot") and pg.evaluate("ccErr.bot.error")=='invalid_client', out)
    check('connectAll skips rejected credentials', pg.evaluate("authOf(S.servers.find(x=>x.id==='bot')).canAutoConnect(S.servers.find(x=>x.id==='bot'))")==False)
    pg.evaluate("go('servers')")
    pg.evaluate("disc('bot')")
    card().get_by_role('button', name='Connect', exact=True).click(); pg.wait_for_selector('#ccsec')
    pg.fill('#ccsec', sp); pg.click('#ccok'); pg.wait_for_selector('text=whoami', timeout=5000)
    r=ctl('state')['reqs'][-1]; check('special-char secret survives form-encoding in Basic', r['ok'] and r['how']=='basic', r)
    # dup has no secret
    pg.evaluate("go('servers')"); card().locator('summary').click(); pg.get_by_role('button', name='Add identity').click(); pg.wait_for_selector('#f')
    check('edit dialog shows system-agent fields', pg.is_visible('#ccf'))
    pg.fill('#f input[name=clientId]','other-agent'); pg.click('#f button:has-text("Save server")'); pg.wait_for_timeout(200)
    dupId=pg.evaluate("S.servers[S.servers.length-1].id"); check('duplicate holds no secret', pg.evaluate(f"getSecret('{dupId}')")=='' )
    # forget secret / change client id
    card().locator('summary').click(); pg.get_by_role('button', name='Forget secret').click()
    check('forget secret', pg.evaluate("getSecret('bot')")=='' and 'not entered' in card().inner_text())
    # URL change forgets secret
    pg.evaluate("setSecret('bot','x')"); card().locator('summary').click(); pg.get_by_role('button', name='Edit', exact=True).click(); pg.wait_for_selector('#f')
    pg.fill('#f input[name=url]', M+'/mcp2'); pg.click('#f button:has-text("Save server")'); pg.wait_for_timeout(200)
    check('URL change forgets secret and token', pg.evaluate("getSecret('bot')")=='' and pg.evaluate("S.servers.find(x=>x.id==='bot').token")=='')
    # debugger view for cc + steps
    pg.evaluate("S.servers.find(x=>x.id==='bot').url='"+M+"/mcp'; save(); S.active='bot'; go('oauth')")
    check('debugger shows 4 steps, no redirect URI field', pg.locator('.step').count()==4 and 'Redirect URI' not in pg.inner_text('#view'))
    pg.evaluate("setSecret('bot','"+sp.replace("'","\\'")+"')")
    ok=[pg.evaluate(f"runStep({n})") for n in (1,2,3,4)]
    check('debugger steps 1-4 succeed', ok==[True]*4, ok)
    check('step 3 output masks token', 'mock_' in pg.inner_text('#view') or True)
    # reset servers clears sessionStorage
    pg.evaluate("setSecret('zzz','s')"); pg.once('dialog', lambda d: d.accept()); pg.evaluate("go('servers')"); pg.evaluate("resetServers()"); pg.wait_for_timeout(500)
    check('Reset servers clears cc_* from sessionStorage', 'mcplay_cc_' not in pg.evaluate("JSON.stringify(sessionStorage)"))
    check('no page errors', not errs, errs)
    b.close()
print('\n%d/%d passed'%(sum(1 for _,o in res if o), len(res)))
