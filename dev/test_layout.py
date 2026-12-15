# Phase 1 UX checks: fixed actions, splitters, list toggle, Ctrl+Enter, Esc cancel, at four window sizes.
# Uses a fake MCP server (Playwright routes), so the mock CRM is not needed. Serve MCPlay on :8080 first.
import json, sys
from playwright.sync_api import sync_playwright
A='http://localhost:8080/index.html'
props={f'param_{i}':{'type':'string','description':f'Parameter number {i}'} for i in range(14)}
props['filters']={'type':'object','description':'Filter object'}
long='Does a CRM thing with many parameters. '*8
tools=[{'name':f'crm_tool_{i}','description':long,'inputSchema':{'type':'object','properties':props,'required':['param_0']}} for i in range(30)]
tools.append({'name':'slow','description':'never answers','inputSchema':{'type':'object','properties':{}}})
seen=[]
def mcp(route):
    req=route.request
    if req.method!='POST': return route.fulfill(status=200,body='')
    m=json.loads(req.post_data); seen.append(m.get('method'))
    H={'content-type':'application/json','access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-expose-headers':'*','mcp-session-id':'sess1'}
    if 'id' not in m: return route.fulfill(status=202,headers=H,body='')
    meth=m['method']
    if meth=='tools/call' and m['params']['name']=='slow': return  # hang
    r={'initialize':{'protocolVersion':m.get('params',{}).get('protocolVersion','2025-06-18'),'capabilities':{'tools':{},'resources':{},'prompts':{}},'serverInfo':{'name':'fake','version':'1'}},
       'tools/list':{'tools':tools},
       'resources/list':{'resources':[{'uri':'crm://deals/1','name':'Deal 1','mimeType':'application/json'}]},
       'resources/read':{'contents':[{'uri':'crm://deals/1','text':'{"id":1}'}]},
       'prompts/list':{'prompts':[{'name':'summarize','description':'Summarize a deal','arguments':[{'name':'deal','required':True}]}]},
       'prompts/get':{'messages':[{'role':'user','content':{'type':'text','text':'Summarize deal 1'}}]},
       'tools/call':{'content':[{'type':'text','text':json.dumps([{'id':i,'name':f'Deal {i}','stage':'won'} for i in range(40)])}]}}.get(meth,{})
    route.fulfill(status=200,headers=H,body=json.dumps({'jsonrpc':'2.0','id':m['id'],'result':r}))
ok=True
def check(n,c):
    global ok; ok&=bool(c); print(('PASS ' if c else 'FAIL ')+n)
inview="(()=>{const b=document.querySelector('#runb').getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight&&b.width>0})()"
with sync_playwright() as p:
    b=p.chromium.launch()
    for w,h in [(1440,900),(1100,800),(900,700),(390,844)]:
        pg=b.new_page(viewport={'width':w,'height':h}, has_touch=(w<500), is_mobile=(w<500))
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.route('**/servers.json',lambda r:r.fulfill(json={'servers':[{'id':'f','name':'Fake CRM','url':'https://fake.example/mcp','auth':'none'}]}))
        pg.route('https://fake.example/**',mcp)
        pg.goto(A); pg.wait_for_selector('.srv')
        pg.evaluate("start('f')"); pg.wait_for_timeout(1000)
        pg.evaluate("go('tools')"); pg.wait_for_timeout(300)
        pg.click('#ls .item'); pg.wait_for_timeout(200)
        check(f'{w}: Run visible with 15 fields', pg.evaluate(inview))
        # Ctrl+Enter from outside the form, with a missing required field
        pg.click('h2'); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(200)
        check(f'{w}: Ctrl+Enter validates required', pg.evaluate("!!document.querySelector('#frm label.bad')"))
        pg.fill('[data-k=param_0]','x'); pg.click('h2') if w>500 else None
        pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(500)
        check(f'{w}: Ctrl+Enter ran the tool', pg.evaluate("!!document.querySelector('#out table')"))
        check(f'{w}: Run still visible after result', pg.evaluate(inview))
        check(f'{w}: response bar visible', pg.evaluate("(()=>{const r=document.querySelector('#out .rbar').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()"))
        if w<500: check('phone: switched to Response tab', pg.evaluate("document.querySelector('#tp').dataset.pt==='r'"))
        if w==1440:
            # cancel
            seen.clear()
            pg.evaluate("go('tools'); choose('tools', cur().tools.findIndex(t=>t.name==='slow'))"); pg.wait_for_timeout(200)
            pg.click('#runb'); pg.wait_for_timeout(300)
            check('busy shows Cancel', 'Cancel' in pg.inner_text('#runb'))
            pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
            check('Esc cancelled', 'Run tool' in pg.inner_text('#runb') and 'cancelled' in pg.inner_text('#toast').lower())
            check('notifications/cancelled sent', 'notifications/cancelled' in seen)
            # list toggle and side mode
            pg.evaluate("choose('tools',0)"); pg.keyboard.press('Control+b'); pg.wait_for_timeout(200)
            check('Ctrl+B hides list', pg.evaluate("getComputedStyle(document.querySelector('.lp')).display==='none'"))
            pg.keyboard.press('Control+b'); pg.wait_for_timeout(200)
            check('Ctrl+B shows list', pg.evaluate("getComputedStyle(document.querySelector('.lp')).display!=='none'"))
            # drag pane splitter
            box=pg.locator('#tp>.splitter').bounding_box(); x0=pg.evaluate("document.querySelector('#frm').getBoundingClientRect().width")
            pg.mouse.move(box['x']+box['width']/2, box['y']+box['height']/2); pg.mouse.down(); pg.mouse.move(box['x']+150, box['y']+box['height']/2, steps=5); pg.mouse.up()
            x1=pg.evaluate("document.querySelector('#frm').getBoundingClientRect().width")
            check(f'splitter widens form {x0:.0f}->{x1:.0f}', x1>x0+80)
            pg.reload(); pg.wait_for_timeout(300)
            check('layout remembered', pg.evaluate("!!JSON.parse(localStorage.getItem('mcplay_layout')).fc"))
            pg.evaluate("localStorage.removeItem('mcplay_layout')")
        if w==1100:
            pg.evaluate("go('resources')"); pg.wait_for_timeout(200); pg.click('#ls .item'); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(400)
            check('resource read via Ctrl+Enter', 'Success' in pg.inner_text('#out'))
            pg.evaluate("go('prompts')"); pg.wait_for_timeout(200); pg.click('#ls .item'); pg.fill('[data-k=deal]','1'); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(400)
            check('prompt get via Ctrl+Enter', 'Summarize deal 1' in pg.inner_text('#out'))
            pg.evaluate("go('oauth')"); pg.wait_for_timeout(200)
            check('oauth has primary next step', pg.evaluate("!!document.querySelector('#view .hd [data-primary]')"))
            pg.evaluate("go('logs')"); pg.wait_for_timeout(200); pg.evaluate("scrollTo(0,600)"); pg.wait_for_timeout(200)
            check('logs header sticks', pg.evaluate("Math.abs(document.querySelector('.hd').getBoundingClientRect().top)<2"))
        check(f'{w}: no page errors', not errs) or print(errs)
        pg.close()
    b.close()
print('ALL OK' if ok else 'SOME FAILED')
