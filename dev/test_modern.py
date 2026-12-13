# 2026-07-28 transport and RFC 9207 iss check, against the mock. Same setup as test_system_agent.py.
import urllib.request
from playwright.sync_api import sync_playwright
M, A = 'http://localhost:8787', 'http://localhost:8080/index.html'
ctl = lambda p: urllib.request.urlopen(M + '/_ctl/' + p).read()
def check(n, c): print(('PASS ' if c else 'FAIL ') + n)
ctl('reset'); ctl('modern?on=1')
with sync_playwright() as p:
    pg = p.chromium.launch().new_page()
    pg.route('**/servers.json', lambda r: r.fulfill(json={'servers': [{'id': 'bot', 'name': 'Bot', 'url': M + '/mcp', 'auth': 'client_credentials', 'clientId': 'forecast-bot'}]}))
    pg.goto(A); pg.wait_for_selector('.srv')
    pg.evaluate("setTimeout(() => start('bot'))"); pg.fill('#ccsec', 'good-secret'); pg.click('#ccok'); pg.wait_for_timeout(1500)
    check('connected statelessly', pg.evaluate("live.bot?.ver === '2026-07-28' && live.bot.tools.length === 2 && !live.bot.sess"))
    check('tool call', 'forecast-bot' in pg.evaluate("rpc('tools/call', {name: 'whoami', arguments: {}}, false, 'bot').then(r => r.content[0].text)"))
    for name, q in [('wrong iss', '&iss=https://evil.example'), ('missing but advertised iss', '')]:
        pg.evaluate("store.pending.set({id: 'bot', v: 'v', st: 's', iss: 'https://as.example', needIss: true})")
        pg.goto(A + '?code=x&state=s' + q); pg.wait_for_timeout(500)
        check(name + ' rejected', 'Issuer mismatch' in pg.inner_text('#toast'))
ctl('modern?on=0')
