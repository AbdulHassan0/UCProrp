"""Browser smoke test for the public, fictional demo. Run with Python Playwright."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import os
import shutil

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"ui-review"
OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    chrome=shutil.which("google-chrome") or shutil.which("chromium")
    browser=p.chromium.launch(executable_path=chrome,headless=True,args=["--no-sandbox"]) if chrome else p.chromium.launch(headless=True)
    for label,width,height in [("desktop",1440,900),("mobile",390,844)]:
        page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce")
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto((ROOT/"index.html").as_uri())
        expect(page.locator("#rows tr")).to_have_count(6)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),label+" dashboard overflow"
        assert page.locator(".sidebar").evaluate("(el)=>getComputedStyle(el).backgroundColor")=="rgb(21, 55, 46)"
        page.screenshot(path=OUT/(label+"-dashboard.png"),full_page=True)
        page.locator("#batch").click()
        expect(page.locator("#batchStatus")).to_contain_text("4 fictional contacts")
        page.locator("#draft").click()
        expect(page.locator("#approve")).to_be_disabled()
        page.locator("#review").check()
        page.locator("#approve").click()
        page.locator("#sent").click()
        page.locator("#response").click()
        page.locator("#ownership").check()
        page.locator("#free").check()
        page.locator("#auth").check()
        page.locator("#handoff").click()
        page.locator("#confirmed").check()
        page.locator("#claim").click()
        expect(page.locator(".detail-head .tag")).to_have_text("Claim simulated")
        page.locator("[data-view=claims]").click()
        expect(page.locator("#rows tr")).to_have_count(1)
        page.locator("[data-view=leads]").click()
        page.locator("#q").fill("no such record")
        expect(page.locator("#rows")).to_contain_text("No matching records")
        page.locator("#q").fill("")
        page.locator("#csvopen").click()
        page.locator("#import").click()
        expect(page.locator("#importResult")).to_contain_text("2 samples imported")
        page.locator("#csvclose").click()
        expect(page.locator("#rows tr")).to_have_count(8)
        page.locator("#reset").click()
        expect(page.locator("#rows tr")).to_have_count(6)
        page.locator("#addIndividual").click()
        expect(page.locator("#rows tr")).to_have_count(1)
        expect(page.locator("#detail")).to_contain_text("fictional owner")
        page.locator("#lookup").click()
        page.locator("#draft").click()
        expect(page.locator("#detail")).to_contain_text("Thank you for requesting optional assistance")
        page.locator("#suppress").click()
        expect(page.locator(".detail-head .tag")).to_have_text("Suppressed")
        page.locator("#ownerFilter").select_option("business")
        expect(page.locator("#rows tr")).to_have_count(6)
        page.locator("#ownerFilter").select_option("all")
        expect(page.locator("#rows tr")).to_have_count(7)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),label+" mixed queue overflow"
        page.locator("#reset").click()
        page.locator("[data-view=sources]").click()
        expect(page.locator("#caExample")).to_contain_text("84M+")
        expect(page.locator("#caExample")).to_contain_text("$15B+")
        expect(page.locator("#caArchiveStatus")).to_contain_text("All four CSV partitions validated")
        expect(page.locator("#caExample")).to_contain_text("3,364,790")
        expect(page.locator("#caBands .ca-band")).to_have_count(8)
        page.locator("#scoreMin").select_option("10")
        expect(page.locator("#scoreSelection")).to_contain_text("2,697,691")
        expect(page.locator("#caReadiness .score-row:visible")).to_have_count(1)
        page.locator("#scoreMin").select_option("0")
        expect(page.locator("#scoreSelection")).to_contain_text("3,364,790")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),label+" California preview overflow"
        page.screenshot(path=OUT/(label+"-california-preview.png"),full_page=True)
        page.locator("[data-view=leads]").click()
        page.locator("nav a[href='owner-demo.html']").click()
        expect(page.locator("h1")).to_have_text("Owner assistance")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),label+" owner overflow"
        page.screenshot(path=OUT/(label+"-owner.png"),full_page=True)
        page.locator("#consent").check()
        page.locator("#add").click()
        page.get_by_label("Request confirmed").check()
        page.get_by_label("Claimant or representative role reviewed").check()
        page.get_by_role("button",name="Complete review").click()
        page.get_by_label("Free state recovery option explained").check()
        page.get_by_label("Claimant will file directly").check()
        page.get_by_role("button",name="Record handoff").click()
        expect(page.locator("#detail")).to_contain_text("No claim submitted")
        page.get_by_role("button",name="Withdraw simulated consent").click()
        expect(page.locator("#detail")).to_contain_text("Consent withdrawn")
        assert not errors,errors
        print(label+": dashboard and owner journey passed")
        page.close()
    browser.close()


# Exercise the real authenticated local server and persistent work desk.
from tempfile import TemporaryDirectory
from threading import Thread
from pilot_store import PilotStore
from private_server import make_server
from owner_intake import OwnerIntake,CONSENT_VERSION
with TemporaryDirectory() as tmp, sync_playwright() as p:
    store=PilotStore(Path(tmp)/"browser.sqlite3")
    store.add("DEMO-091","Demo Desk LLC","Houston",900000)
    password="browser-test-password-123"
    server=make_server(store,password,0)
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    base=f"http://127.0.0.1:{server.server_port}"
    chrome=shutil.which("google-chrome") or shutil.which("chromium")
    browser=p.chromium.launch(executable_path=chrome,headless=True,args=["--no-sandbox"]) if chrome else p.chromium.launch(headless=True)
    try:
        page=browser.new_page(viewport={"width":1440,"height":900},http_credentials={"username":"operator","password":password},reduced_motion="reduce")
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(base+"/desk")
        expect(page.locator("#tasks")).to_contain_text("Research sample contact")
        page.get_by_role("button",name="Defer",exact=True).click()
        expect(page.locator("#tasks")).to_contain_text("No matching tasks")
        page.locator("#visibility").select_option("deferred")
        page.get_by_role("button",name="Resume",exact=True).click()
        page.locator("#visibility").select_option("active")
        page.get_by_role("link",name="Open workspace").click()
        expect(page.locator("#search")).to_have_value("DEMO-091")
        expect(page.locator("#detail")).to_contain_text("Demo Desk LLC")
        page.get_by_role("button",name="Run fixture research").click()
        expect(page.locator("#detail")).to_contain_text("@demo-091.example")
        page.goto(base+"/owners")
        page.locator("#sample").click()
        page.locator("#consent").check()
        page.locator("#add").click()
        expect(page.locator("#rows")).to_contain_text("Demo Individual")
        page.get_by_label("Confirmed the owner requested assistance").check()
        page.get_by_label("Confirmed claimant or representative role (not ownership proof)").check()
        page.get_by_role("button",name="Review inquiry").click()
        page.get_by_label("Free state option explained").check()
        page.get_by_label("Claimant will file directly").check()
        page.get_by_role("button",name="Record handoff").click()
        expect(page.locator("#rows")).to_contain_text("handoff")
        page.goto(base+"/desk")
        expect(page.locator("#cases")).to_contain_text("Handoff recorded")
        page.get_by_label("Confirmed simulated claimant report (not a real filing)").check()
        page.get_by_role("button",name="Record status").click()
        expect(page.locator("#cases")).to_contain_text("Sample filing reported")
        page.screenshot(path=OUT/"private-desktop.png",full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"private desk mobile overflow"
        page.screenshot(path=OUT/"private-mobile.png",full_page=True)
        assert not errors,errors
        page.goto(base+"/california")
        expect(page.locator("#report")).to_contain_text("No verified bulk-file report available")
        expect(page.get_by_role("button",name="Load fictional sample")).to_have_count(0)
        expect(page.locator("#caseScore")).to_be_disabled()
        page.locator("#caseBalance").fill("5000")
        page.locator("#caseOwners").fill("1")
        page.locator("#casePending").fill("0")
        page.locator("#casePaid").fill("0")
        page.locator("#caseConsent").check()
        page.locator("#caseScore").click()
        expect(page.locator("#caseResult")).to_contain_text("10/10")
        page.locator("#casePending").fill("1")
        page.locator("#caseScore").click()
        expect(page.locator("#caseResult")).to_contain_text("3/10")
        expect(page.locator("main")).to_contain_text("84M+")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"California mobile overflow"
        page.screenshot(path=OUT/"private-california-mobile.png",full_page=True)
        page.set_viewport_size({"width":1440,"height":900})
        page.reload()
        expect(page.locator("#report")).to_contain_text("No verified bulk-file report available")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"California desktop overflow"
        page.screenshot(path=OUT/"private-california-desktop.png",full_page=True)
        assert not errors,errors
        print("California market: authenticated report workflow passed")
        print("Private desk: authenticated local workflow passed")
    finally:
        browser.close()
        server.shutdown()
        server.server_close()
        thread.join()
