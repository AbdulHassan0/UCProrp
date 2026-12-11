"""Before and after screenshots of uploaded baseline and Sprint 5. Loopback only."""
import argparse,functools,threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
BANNER="TEST DATA - NOT REAL OWNERS - NO ACTIVITY OCCURS"
MODEL="ASSUMPTION MODEL, not a forecast"
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def run(root,out):
    out.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin="http://127.0.0.1:"+str(server.server_port)+"/"
    try:
        with sync_playwright() as p,p.chromium.launch(headless=True) as browser:
            for label,w,h in (("desktop",1440,1000),("mobile",390,844)):
                ctx=browser.new_context(viewport={"width":w,"height":h},service_workers="block")
                denied=[];errors=[]
                def intercept(route):
                    if route.request.method!="GET" or not route.request.url.startswith(origin):denied.append(1);route.abort()
                    else:route.continue_()
                ctx.route("**/*",intercept)
                page=ctx.new_page();page.on("pageerror",lambda e:errors.append(1))
                before=origin+"before/phase2/"
                after=origin+"after/phase2/"
                def snap(phase,item):page.screenshot(path=out/(label+"-"+phase+"-"+item+".png"),full_page=True)
                page.goto(before+"#leads");expect(page.locator("#lead-rows tr")).to_have_count(50);snap("before","1-scoring")
                page.locator("#lead-rows tr").first.click();expect(page.locator("#case-title")).to_contain_text("TEST Owner");snap("before","2-contact")
                page.goto(before+"#today");expect(page.locator("#brief")).to_contain_text("1800");snap("before","3-ui")
                page.goto(before+"#leads");expect(page.locator("#lead-rows tr")).to_have_count(50);snap("before","4-explorer")
                page.goto(after+"#leads");expect(page.locator("#leadRows tr")).to_have_count(25,timeout=30000)
                expect(page.locator("#leadCount")).to_contain_text("1,800")
                def evs():return page.locator("#leadRows tr").evaluate_all("(rs)=>rs.map(r=>Number(r.dataset.ev))")
                first=evs();assert first==sorted(first,reverse=True)
                page.locator("#response").fill("150");expect(page.locator("#responseOut")).to_have_text("150%");assert evs()!=first
                page.locator("#approval").fill("50");expect(page.locator("#approvalOut")).to_have_text("50%");page.locator("#resetAssume").click();assert evs()==first
                page.locator("#segment").select_option("small_business");expect(page.locator("#leadCount")).not_to_contain_text("1,800")
                page.locator("#minValue").fill("999999999");expect(page.locator("#leadEmpty")).to_be_visible()
                page.locator("#clearFilters").click();expect(page.locator("#leadRows tr")).to_have_count(25)
                snap("after","1-scoring");page.locator("#leadRows button").first.click()
                expect(page.locator("#waterfall")).to_contain_text("Net EV");expect(page.locator("#stages .stage")).to_have_count(5);snap("after","1-score-detail");snap("after","3-claim-assistant")
                page.locator("#nav button[data-route=leads]").click();page.locator("#contactFilter").select_option("abstain")
                expect(page.locator("#leadRows tr").first).to_contain_text("abstain");page.locator("#leadRows button").first.click()
                expect(page.locator("#stages .stage")).to_have_count(5);expect(page.locator("#approve")).to_be_disabled();snap("after","2-contact")
                page.locator("#reviewCase").click();expect(page.locator("#reviewDetail")).to_be_visible()
                page.locator("[data-decision=accepted]").click();expect(page.locator("#reviewTitle")).to_contain_text("accepted")
                page.locator("[data-decision=needs-more-evidence]").click();expect(page.locator("#reviewTitle")).to_contain_text("needs-more-evidence")
                page.locator("[data-decision=rejected]").click();expect(page.locator("#reviewTitle")).to_contain_text("rejected")
                snap("after","2-review")
                page.locator("#nav button[data-route=leads]").click();page.locator("#clearFilters").click();page.locator("#leadRows button").first.click()
                old=page.locator("#caseTitle").inner_text();page.locator("#caseTitle").click();page.evaluate("document.activeElement.blur()");page.keyboard.press("j");assert page.locator("#caseTitle").inner_text()!=old;page.keyboard.press("k");expect(page.locator("#caseTitle")).to_have_text(old)
                page.keyboard.press("r");expect(page.locator("#review")).to_be_visible()
                # Find an eligible pending draft by the verified contact filter.
                page.locator("#nav button[data-route=leads]").click()
                page.locator("#contactFilter").select_option("verified")
                page.locator("#leadRows button").first.click()
                expect(page.locator("#approve")).to_be_enabled()
                page.once("dialog",lambda dialog:dialog.accept())
                page.locator("#caseTitle").click();page.evaluate("document.activeElement.blur()")
                page.keyboard.press("a")
                expect(page.locator("#draftState")).to_contain_text("approved TEST")
                expect(page.locator("#approve")).to_be_disabled()
                page.locator("#nav button[data-route=leads]").click();page.locator("#clearFilters").click()
                page.locator("#nav button[data-route=today]").click();page.locator("#theme").click();expect(page.locator("html")).to_have_attribute("data-theme","dark");snap("after","3-ui-dark");page.locator("#theme").click();snap("after","3-ui")
                page.locator("#nav button[data-route=score]").click();expect(page.locator("#score")).to_contain_text("v3");expect(page.locator("#score a")).to_have_attribute("href",__import__("re").compile("SCORING.md$"));snap("after","1-method")
                page.locator("#nav button[data-route=explorer]").click();expect(page.locator("#bands tr")).to_have_count(8);page.locator("#floor").fill("500");expect(page.locator("#bounds")).to_contain_text("3,360,229")
                page.locator("#floor").fill("750");expect(page.locator("#bounds")).to_contain_text("1,786,003");expect(page.locator("#bounds")).to_contain_text("3,360,229")
                page.locator("#preset").select_option("small_business");expect(page.locator("#floor")).to_have_value("1965.94")
                snap("after","4-explorer")
                # Real matcher TEST output supplied via browser file picker, not a network upload.
                from business_archive_match import test_fixture_run
                import json
                page.locator("#nav button[data-route=leads]").click()
                page.locator("#reviewedFile").set_input_files({"name":"TEST-reviewed-matches.json","mimeType":"application/json","buffer":json.dumps(test_fixture_run()).encode()})
                expect(page.locator("#importStatus")).to_contain_text("4 TEST owner groups / 5 TEST properties")
                expect(page.locator("#leadRows tr")).to_have_count(4)
                page.locator("#leadRows button").first.click()
                expect(page.locator("#caseTitle")).to_contain_text("TEST Owner")
                expect(page.locator("#approve")).to_be_disabled()
                expect(page.locator("#stages .stage")).to_have_count(5)
                snap("after","5-imported-claim-assistant")
                page.locator("#nav button[data-route=leads]").click()
                bad=test_fixture_run();bad.pop("label")
                page.locator("#reviewedFile").set_input_files({"name":"TEST-nonlabelled.json","mimeType":"application/json","buffer":json.dumps(bad).encode()})
                expect(page.locator("#realNotice")).to_contain_text("REAL DATA LOADED, LOCAL ONLY")
                expect(page.locator("#leadCount")).to_contain_text("1,800")
                page.locator("#clearReviewed").click();expect(page.locator("#realNotice")).to_be_hidden()
                bad=test_fixture_run();bad["version"]="TEST-wrong-version"
                page.locator("#reviewedFile").set_input_files({"name":"TEST-invalid.json","mimeType":"application/json","buffer":json.dumps(bad).encode()})
                expect(page.locator("#importStatus")).to_contain_text("Unsupported matcher version")
                page.locator("#loadReviewedTest").click();expect(page.locator("#leadCount")).to_contain_text("4 TEST groups")
                page.reload();expect(page.locator("#leadCount")).to_contain_text("1,800")
                expect(page.locator("#realNotice")).to_be_hidden()
                for route in ("today","leads","case","review","score","explorer","pipeline","compliance","settings"):
                    page.locator("#nav button[data-route="+route+"]").click();expect(page.locator("#"+route)).to_be_visible();expect(page.locator("#testBanner")).to_contain_text(BANNER);expect(page.locator("#testBanner")).to_contain_text(MODEL);assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Horizontal page overflow"
                assert not denied and not errors,"Unexpected browser request or JS error"
                failed=ctx.new_page()
                failed.route("**/after/phase2/data.js",lambda route:route.abort())
                failed.goto(after);expect(failed.locator("#error")).to_be_visible();failed.close()
                print("Sprint 5 "+label+": before/after screenshots, scoring filters/sliders, evidence review, dark/keyboard, explorer bounds, nine routes and zero unexpected requests passed")
                ctx.close()
    finally:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--screenshots",type=Path,required=True);a=p.parse_args();run(a.root,a.screenshots)
