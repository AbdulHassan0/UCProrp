"""Loopback-only browser check of the candidate Pages artifact. Never click external links."""
import argparse,functools,threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
from build_safe_pages import BANNER,MODEL,ROUTES,verify_layout
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def check(site):
    names=verify_layout(site)
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(site)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin="http://127.0.0.1:"+str(server.server_port)
    allowed={origin+"/"+n for n in names}|{origin+"/",origin+"/phase2/"}
    try:
        with sync_playwright() as p,p.chromium.launch(headless=True) as browser:
            for label,w,h in (("desktop",1440,1000),("mobile",390,844)):
                ctx=browser.new_context(viewport={"width":w,"height":h},service_workers="block")
                denied=[]
                def intercept(route):
                    r=route.request
                    if r.method!="GET" or r.url.split("#")[0] not in allowed:
                        denied.append(1);route.abort()
                    else:route.continue_()
                ctx.route("**/*",intercept)
                page=ctx.new_page()
                for name in ("index.html","california-claim.html","claim-assistant.html","recovery-score.html"):
                    response=page.goto(origin+"/"+name)
                    if not response or response.status!=200:raise ValueError("Preserved root route unavailable")
                    page.wait_for_load_state("networkidle")
                    if name=="claim-assistant.html":
                        expect(page.locator("#rootTestBanner")).to_contain_text(BANNER)
                        expect(page.locator("#listFile")).to_be_disabled()
                        expect(page.locator("#rankedQueueLink")).to_have_attribute("href","phase2/#case")
                        page.locator("#listMode").select_option("examples")
                        for i in range(1,6):
                            expect(page.locator("#selectedName")).to_have_text(f"TEST Owner {i:04d}")
                            expect(page.locator("#selectedId")).to_have_text(f"TEST-EX-{i}")
                            if i<5:page.locator("#claimNext").click()
                        page.locator("#listMode").select_option("preferred")
                        page.locator("#loadTestSample").click()
                        expect(page.locator("#selectedName")).to_contain_text("TEST Owner")
                        page.locator("#rankedQueueLink").click()
                        expect(page.locator("#case")).to_be_visible()
                        expect(page.locator("#queueLabel")).to_contain_text("Best opportunities")
                        expect(page.locator("#queuePosition")).to_contain_text("Opportunity 1 of ")
                        first=page.locator("#caseSubtitle").inner_text()
                        expect(page.locator("#prevLead")).to_be_disabled()
                        page.locator("#nextLead").click()
                        expect(page.locator("#queuePosition")).to_contain_text("Opportunity 2 of ")
                        assert page.locator("#caseSubtitle").inner_text()!=first
                        page.locator("#prevLead").click()
                        expect(page.locator("#caseSubtitle")).to_have_text(first)
                        expect(page.locator("#readinessOnly")).to_be_checked()
                        expect(page.locator("#caseMetrics")).to_contain_text("Classifier confidence")
                        expect(page.locator("#case")).to_contain_text("No real matches loaded")
                        page.locator("#readinessOnly").uncheck()
                        expect(page.locator("#readinessExcluded")).to_have_text("0 excluded by readiness")
                        page.locator("#reviewExcluded").click()
                        expect(page.locator("#queueLabel")).to_contain_text("Excluded owner types")
                        expect(page.locator("#approve")).to_be_disabled()
                        page.locator("#bestQueueButton").click()
                        page.locator("#readinessOnly").check()
                for view in ROUTES:
                    page.goto(origin+"/phase2/#"+view)
                    expect(page.locator("#"+view)).to_be_visible()
                    banner=page.locator("#testBanner")
                    expect(banner).to_be_visible()
                    expect(banner).to_contain_text(BANNER)
                    expect(banner).to_contain_text(MODEL)
                    page.wait_for_load_state("networkidle")
                # Exercise local pagination and case navigation, not external navigation.
                page.get_by_role("button",name="Leads",exact=True).click()
                expect(page.locator("#leadRows tr")).to_have_count(25)
                page.locator("#nextPage").click()
                expect(page.locator("#pageLabel")).to_contain_text("Page 2")
                page.locator("#leadRows button").first.click()
                expect(page.locator("#caseTitle")).to_contain_text("TEST Owner")
                expect(page.locator("#stages .stage")).to_have_count(5)
                page.locator("#nav button[data-route=leads]").click()
                page.locator("#loadReviewedTest").click()
                expect(page.locator("#leadRows tr")).to_have_count(4)
                expect(page.locator("#importStatus")).to_contain_text("4 TEST owner groups / 5 TEST properties")
                page.locator("#clearReviewed").click()
                expect(page.locator("#leadCount")).to_contain_text("1,800")
                page.locator("#nav button[data-route=roster]").click()
                expect(page.locator("#rosterForm")).to_be_visible()
                page.locator("#rosterExample").click()
                page.locator("#rosterForm button[type=submit]").click()
                expect(page.locator("#rosterRows")).to_contain_text("TEST Owner 0001")
                page.locator("#clearRoster").click()
                expect(page.locator("#exportRoster")).to_be_disabled()
                if denied:raise ValueError("Blocked external or unexpected browser request")
                print("Pages "+label+": four preserved root pages HTTP 200, ten TEST routes banner visible, zero unexpected requests")
                ctx.close()
    finally:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("site",type=Path);check(p.parse_args().site)
