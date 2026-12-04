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
