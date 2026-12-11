"""Render a private TEST desk using system Chromium/Chrome or Firefox."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from pilot_store import PilotStore
from private_server import make_server
from synthetic_case import run_test_case

with TemporaryDirectory() as tmp, sync_playwright() as playwright:
    db = Path(tmp)/"TEST.sqlite3"
    run_test_case(db, lambda step, payload: None)
    store = PilotStore(db)
    store.add("DEMO-901","Demo TEST Workshop","Other",500000)
    store.research("DEMO-901")
    store.draft("DEMO-901")
    server = make_server(store,"TEST-sandbox-password",0)
    Thread(target=server.serve_forever,daemon=True).start()
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    engine = playwright.chromium if chrome else playwright.firefox
    executable = chrome or shutil.which("firefox")
    if not executable:
        raise SystemExit("System browser unavailable")
    try:
        with engine.launch(executable_path=executable,headless=True) as browser:
            page = browser.new_page(http_credentials={"username":"operator","password":"TEST-sandbox-password"})
            page.goto(f"http://127.0.0.1:{server.server_port}/desk")
            expect(page.locator("#briefing")).to_contain_text("$250.00")
            expect(page.locator("#approvals")).to_contain_text("Review sample outreach")
            expect(page.locator("#briefing")).to_contain_text("Human approvals needed: 1")
            print("TEST daily briefing and human approval rendered in system browser")
    finally:
        server.shutdown()
        server.server_close()
