"""TEST-only desktop/mobile E2E; private loopback authentication."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import shutil
from playwright.sync_api import sync_playwright,expect
from pilot_store import PilotStore
from private_server import make_server
with TemporaryDirectory() as tmp,sync_playwright() as p:
    server=make_server(PilotStore(Path(tmp)/"TEST.sqlite"),"TEST-sandbox-password",0)
    Thread(target=server.serve_forever,daemon=True).start()
    chrome=shutil.which("google-chrome") or shutil.which("chromium")
    firefox=shutil.which("firefox")
    if not chrome and not firefox:raise SystemExit("System browser unavailable")
    try:
        with (p.chromium if chrome else p.firefox).launch(executable_path=chrome or firefox,headless=True) as b:
            page=b.new_page(http_credentials={"username":"operator","password":"TEST-sandbox-password"},viewport={"width":1280,"height":900})
            page.goto(f"http://127.0.0.1:{server.server_port}/phase2")
            expect(page.get_by_text("No TEST drafts awaiting review.",exact=False)).to_be_visible()
            page.get_by_role("button",name="Load TEST fixtures").click()
            expect(page.locator("#brief")).to_contain_text("1800",timeout=30000)
            page.locator("#approval-queue details summary").first.click()
            expect(page.locator("#approval-queue input").first).to_be_enabled()
            page.locator("#approval-queue input").first.check()
            page.on("dialog",lambda dialog:dialog.accept())
            page.get_by_role("button",name="Approve selected TEST drafts").click()
            expect(page.locator("#brief")).to_contain_text("approved TEST")
            page.get_by_role("button",name="Leads",exact=True).click()
            expect(page.locator("#lead-rows tr")).to_have_count(50)
            page.get_by_role("button",name="Next",exact=True).click()
            expect(page.locator("#page-label")).to_contain_text("Page 2")
            page.locator("#lead-rows tr").first.focus()
            page.keyboard.press("Enter")
            expect(page.locator("#case-evidence")).to_contain_text("Delivery")
            expect(page.locator("#case-owner")).to_contain_text("V3 tier")
            page.set_viewport_size({"width":390,"height":844})
            expect(page.locator("#case-title")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            print("TEST Phase 2 browser: empty state, seed, exact draft review, approval, keyset pagination, keyboard case, mobile layout")
    finally:server.shutdown();server.server_close()
