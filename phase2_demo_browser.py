"""Browser verification for the standalone static TEST preview, no backend."""
import argparse,functools,threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
from phase2_demo_build import BANNER,MODEL
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",required=True)
    p.add_argument("--screenshots",required=True)
    a=p.parse_args();site=Path(a.site).resolve();out=Path(a.screenshots);out.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(site.parent)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin="http://127.0.0.1:"+str(server.server_port);url=origin+"/"+site.name+"/"
    try:
        with sync_playwright() as p:
            with p.chromium.launch(headless=True) as browser:
                for label,w,h in (("desktop",1440,1000),("mobile",390,844)):
                    page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1)
                    violations=[];errors=[]
                    page.on("pageerror",lambda error:errors.append(str(error)))
                    def intercept(route):
                        r=route.request
                        if r.method!="GET" or not r.url.startswith(url):
                            violations.append("Unexpected network access");route.abort()
                        else:route.continue_()
                    page.route("**/*",intercept)
                    page.goto(url)
                    expect(page.locator("#brief")).to_contain_text("1800",timeout=30000)
                    for view in ("today","leads","case","pipeline","compliance","settings"):
                        page.goto(url+"#"+view)
                        expect(page.locator("#"+view)).to_be_visible()
                        expect(page.locator(".demo-banner")).to_contain_text(BANNER)
                        expect(page.locator(".demo-banner")).to_contain_text(MODEL)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Layout overflow"
                        if view=="leads":
                            expect(page.locator("#lead-rows tr")).to_have_count(50)
                        if view=="pipeline":
                            expect(page.locator("#pipeline-counts")).to_contain_text("1800")
                        page.screenshot(path=out/(label+"-"+view+".png"),full_page=True)
                    page.get_by_role("button",name="Leads",exact=True).click()
                    expect(page.locator("#lead-rows tr")).to_have_count(50)
                    page.get_by_role("button",name="Next",exact=True).click()
                    expect(page.locator("#page-label")).to_contain_text("Page 2")
                    page.locator("#lead-rows tr").first.click()
                    expect(page.locator("#case-title")).to_contain_text("TEST Owner")
                    expect(page.locator("#case-evidence")).to_contain_text("DISABLED")
                    page.screenshot(path=out/(label+"-selected-case.png"),full_page=True)
                    page.get_by_role("button",name="Today",exact=True).click()
                    page.locator("#approval-queue details summary").first.click()
                    expect(page.locator("#approval-queue input").first).to_be_enabled()
                    page.locator("#approval-queue input").first.check()
                    page.on("dialog",lambda d:d.accept())
                    page.get_by_role("button",name="Approve selected TEST drafts").click()
                    expect(page.locator("#brief")).to_contain_text("approved TEST")
                    page.reload()
                    expect(page.locator("#brief")).to_contain_text("1800")
                    expect(page.locator("#brief")).not_to_contain_text("approved TEST")
                    assert not violations and not errors,"Unexpected network or JS error"
                    page.close()
        print("TEST static preview: 6 hash routes, desktop/mobile, 1800 groups, local pagination/review, reset and no external requests passed")
    finally:server.shutdown();server.server_close()
if __name__=="__main__":main()
