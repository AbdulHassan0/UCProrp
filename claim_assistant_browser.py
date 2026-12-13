"""Browser regression for reviewed public TEST assistant; no file import or network."""
import threading,functools,subprocess,sys
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"ui-review";OUT.mkdir(exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin="http://127.0.0.1:"+str(server.server_port)
try:
    subprocess.run([sys.executable,"-m","playwright","install","chromium"],check=True,stdout=subprocess.DEVNULL)
    with sync_playwright() as p,p.chromium.launch(headless=True) as browser:
        for label,w,h in [("desktop",1440,1000),("mobile",390,844)]:
            page=browser.new_page(viewport={"width":w,"height":h})
            denied=[]
            def intercept(route):
                if route.request.url.startswith(origin+"/") and route.request.method=="GET":route.continue_()
                else:denied.append(1);route.abort()
            page.route("**/*",intercept)
            page.goto(origin+"/claim-assistant.html")
            expect(page.locator("#rootTestBanner")).to_contain_text("TEST DATA")
            expect(page.locator("#reviewCaution")).to_contain_text("Owner-type classification accuracy is unmeasured")
            expect(page.locator("input[type=file]")).to_have_count(0)
            expect(page.locator("#rankedQueueLink")).to_have_attribute("href","phase2/#case")
            expect(page.locator("#rankedQueueLink")).to_be_visible()
            expect(page.locator("#reviewCaution")).to_contain_text("No real matches loaded")
            expect(page.locator("#activeClaim")).to_have_count(0)
            page.screenshot(path=OUT/(label+"-assistant-ranked-entry.png"),full_page=True)
            assert not denied
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.close()
    print("TEST root Claim Assistant: no legacy records, ranked entry and no imports passed desktop/mobile")
finally:server.shutdown();server.server_close()
