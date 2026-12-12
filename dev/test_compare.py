# Phase 2/4 check: Compare and the scenario grid. Same setup as test_system_agent.py (mock on 8787, repo on 8080).
import json, urllib.request
from playwright.sync_api import sync_playwright
M='http://localhost:8787'
def ctl(p): return json.load(urllib.request.urlopen(M+'/_ctl/'+p))
SERVERS={"servers":[
 {"id":"a","name":"Agent A","url":M+"/mcp","auth":"client_credentials","clientId":"pipeline-bot","scopes":"crm:deals.read"},
 {"id":"b","name":"Agent B","url":M+"/mcp","auth":"client_credentials","clientId":"pipeline-bot","clientAuth":"post","scopes":"crm:deals.read crm:deals.write"}],
 "scenarios":[{"name":"Who am I","tool":"whoami"},{"name":"Missing tool","tool":"whoami_permissions"}]}
res=[]
def check(n,c,info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+(' | '+str(info) if (info and not c) else ''))
ctl('reset')
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/servers.json', lambda r: r.fulfill(json=SERVERS))
    pg.goto('http://localhost:8080/index.html'); pg.wait_for_selector('.srv')
    pg.evaluate("go('compare')")
    check('one identity: asks for two', 'Connect two or more' in pg.inner_text('#view'))
    for i in ('a','b'):
        pg.evaluate(f"setSecret('{i}','good-secret')"); pg.evaluate(f"connect('{i}')"); pg.wait_for_function(f"live['{i}']", timeout=5000)
    pg.evaluate("go('compare')"); pg.wait_for_selector('#cids')
    t=pg.inner_text('#view')
    check('both identities labelled system agent + client id', t.count('system agent')>=2 and 'pipeline-bot' in t)
    pg.evaluate("cmpTool='whoami'; vCompare()"); pg.click('#cgo'); pg.wait_for_selector('.cmp .col'); pg.wait_for_timeout(400)
    check('single run: two columns', pg.locator('.cmp .col').count()==2)
    check('single run: results differ (different scopes)', 'Results differ' in pg.inner_text('#cout') and pg.locator('.cmp .col.diff').count()>=1, pg.inner_text('#cout')[:200])
    pg.click('button:has-text("Add to grid")'); pg.wait_for_timeout(200)
    check('Add to grid stores a scenario in localStorage', len(json.loads(pg.evaluate("localStorage.getItem(LS+'_scen')")))==1)
    pg.click('#ggo'); pg.wait_for_function("!gridBusy", timeout=8000)
    g=pg.inner_text('#gout')
    check('grid has preset + user rows', 'Who am I' in g and 'Missing tool' in g, g[:300])
    check('grid: unlisted tool is called and marked', 'not listed' in g, g[:300])
    check('grid: differing cell flagged', pg.locator('#gout td.diff').count()>=2, pg.locator('#gout td.diff').count())
    ls=pg.evaluate("JSON.stringify(localStorage)"); check('secret not in localStorage after grid', 'good-secret' not in ls)
    pg.once('dialog', lambda d: d.accept()); pg.evaluate("go('servers')"); pg.evaluate("resetServers()"); pg.wait_for_timeout(600)
    check('Reset servers clears saved scenarios', pg.evaluate("localStorage.getItem(LS+'_scen')") is None)
    check('no page errors', not errs, errs)
    b.close()
print('%d/%d passed'%(sum(res),len(res)))
