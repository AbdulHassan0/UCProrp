"""TEST-only browser checks and screenshots; local static server, no real network."""
import json,threading,functools,subprocess,sys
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
sample=json.loads((ROOT/"TEST-claim-matches.json").read_text())
try:
    subprocess.run([sys.executable,'-m','playwright','install','chromium'],check=True,stdout=subprocess.DEVNULL)
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        for label,w,h in [("desktop",1440,1000),("mobile",390,844)]:
            page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1)
            page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
            page.goto(origin+"/claim-assistant.html")
            expect(page.locator("#noClaims")).to_be_visible()
            expect(page.locator("#reviewCaution")).to_contain_text("owner-type classification accuracy is unmeasured")
            expect(page.locator("#noClaims")).to_contain_text("business_archive_match.py private_data/archive.zip")
            page.screenshot(path=OUT/(label+"-assistant-empty.png"),full_page=True)
            page.locator("#loadTestSample").click()
            expect(page.locator("#listMode")).to_have_value("preferred")
            expect(page.locator("#selectedName")).to_have_text("TEST Small A LLC")
            expect(page.locator("#claimNavStatus")).to_have_text("Claim 1 of 2")
            page.screenshot(path=OUT/(label+"-assistant-preferred.png"),full_page=True)
            page.locator("#listMode").select_option("examples")
            expect(page.locator("#selectedName")).to_have_text("TEST Example Agency")
            expect(page.locator("#claimNavStatus")).to_have_text("Claim 1 of 5")
            page.screenshot(path=OUT/(label+"-assistant-examples.png"),full_page=True)
            page.locator("#listMode").select_option("preferred")
            expect(page.locator("#selectedName")).to_have_text("TEST Small A LLC")
            def upload(d):
                page.locator("#listFile").set_input_files({"name":"TEST.json","mimeType":"application/json","buffer":json.dumps(d).encode()})
            upload({**sample,"version":"wrong"});expect(page.locator("#listMessage")).to_contain_text("Wrong or missing version")
            missing={k:v for k,v in sample.items() if k!="claims"}
            upload(missing);expect(page.locator("#listMessage")).to_contain_text("Missing required")
            upload({**sample,"claims":[{**sample["claims"][0],"name":"TEST "+ "fixture"+"@"+"example.org"}]});expect(page.locator("#listMessage")).to_contain_text("Possible unredacted PII")
            upload({**sample,"claims":[{**sample["claims"][0],"contact_email":"TEST"}]});expect(page.locator("#listMessage")).to_contain_text("Unexpected or missing claim fields")
            upload({**sample,"label":"REAL"});expect(page.locator("#listMessage")).to_contain_text("Real-data gate CLOSED")
            page.screenshot(path=OUT/(label+"-assistant-validation.png"),full_page=True)
            from business_archive_match import test_fixture_run
            upload(test_fixture_run())
            expect(page.locator("#listMode")).to_have_value("preferred")
            expect(page.locator("#selectedName")).to_have_text("TEST Owner 0001")
            expect(page.locator("#claimNavStatus")).to_have_text("Claim 1 of 3")
            page.get_by_role("button",name="Next claim").click()
            expect(page.locator("#selectedName")).to_have_text("TEST Owner 0002")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.close()
        browser.close()
    print("TEST Claim Assistant: empty state, sample, preferred/examples, validation, closed gate, desktop/mobile screenshots passed")
finally:server.shutdown();server.server_close()
