"""A-10 browser regression. Only generated TEST archives and TEST screenshots."""
import json,subprocess,sys,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parent
def run():
    out=ROOT/"ui-review";out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="TEST-ranked-") as tmp,sync_playwright() as p,p.chromium.launch(headless=True) as browser:
        ranked=Path(tmp)/"TEST-ranked.json"
        result=subprocess.run([sys.executable,str(ROOT/"rank_archive_local.py"),"--test-fixtures","--confirm-private","--output",str(ranked)],check=True,capture_output=True,text=True)
        stats=json.loads(result.stdout);assert stats["minimum_cell"]==10
        data=json.loads(ranked.read_text());assert data["mode"]=="TEST" and all(g["display"].startswith("TEST ") for g in data["queue"]+data["excluded"])
        for label,w,h in (("desktop",1440,1000),("mobile",390,844)):
            ctx=browser.new_context(viewport={"width":w,"height":h},accept_downloads=True,service_workers="block")
            ctx.route("http**/*",lambda route:route.abort())
            page=ctx.new_page();requests=[];errors=[];console=[]
            page.on("pageerror",lambda e:errors.append(1));page.on("console",lambda m:console.append(1))
            page.goto((ROOT/"local_reviewed_reader.html").as_uri());page.on("request",lambda r:requests.append(1))
            page.locator("#rankedFile").set_input_files(str(ranked))
            expect(page.locator("#banner")).to_have_text("TEST DATA - NOT REAL OWNERS - NO ACTIVITY OCCURS")
            expect(page.locator("#rankTitle")).to_have_text(data["queue"][0]["display"])
            expect(page.locator("#rankType")).to_contain_text("UNVERIFIED owner type")
            expect(page.locator("#rankPrev")).to_be_disabled()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Reader viewport overflow"
            page.screenshot(path=out/(label+"-a10-ranked.png"),full_page=True)
            page.locator(".rankCheck").first.check()
            page.locator("#rankSkip").click()
            expect(page.locator("#rankTitle")).to_have_text(data["queue"][1]["display"])
            page.evaluate("document.activeElement.blur()");page.keyboard.press("ArrowLeft")
            expect(page.locator("#rankDecision")).to_contain_text("skipped");expect(page.locator(".rankCheck").first).to_be_checked()
            page.evaluate("document.activeElement.blur()");page.keyboard.press("ArrowRight")
            expect(page.locator("#rankTitle")).to_have_text(data["queue"][1]["display"])
            page.locator("#rankNext").click();expect(page.locator("#rankTitle")).to_have_text(data["queue"][2]["display"])
            page.locator("#rankNext").click();expect(page.locator("#rankEmpty")).to_be_visible();expect(page.locator("#rankNext")).to_be_disabled()
            with page.expect_download() as dl:page.locator("#rankExport").click()
            progress=json.loads(Path(dl.value.path()).read_text());assert set(progress)=={"version","dataset","decisions"}
            assert len(progress["decisions"])==3 and all(set(x)=={"key","decision","checks"} and len(x["key"])==64 for x in progress["decisions"])
            assert next(x for x in progress["decisions"] if x["key"]==data["queue"][0]["key"])["decision"]=="skipped"
            assert not any(g["display"] in json.dumps(progress) for g in data["queue"]+data["excluded"])
            page.locator("#clear").click();expect(page.locator("#ranked")).to_be_hidden();expect(page.locator("#banner")).to_be_hidden();expect(page.locator("#rankTitle")).to_have_text("")
            page.locator("#rankedFile").set_input_files(str(ranked))
            expect(page.locator("#rankTitle")).to_have_text(data["queue"][0]["display"])
            expect(page.locator("#rankImport")).to_be_enabled()
            page.locator("#rankImport").set_input_files({"name":"TEST-progress.json","mimeType":"application/json","buffer":json.dumps(progress).encode()})
            expect(page.locator("#rankEmpty")).to_be_visible();expect(page.locator("#rankProgress")).to_contain_text("restored")
            invalid=dict(progress,dataset="0"*64)
            page.locator("#rankImport").set_input_files({"name":"TEST-invalid.json","mimeType":"application/json","buffer":json.dumps(invalid).encode()})
            expect(page.locator("#rankProgress")).to_contain_text("refused");expect(page.locator("#rankEmpty")).to_be_visible()
            page.locator("#rankView").click();expect(page.locator("#rankHeading")).to_contain_text("Excluded review")
            expect(page.locator("#rankTier")).to_have_text("Excluded")
            page.screenshot(path=out/(label+"-a10-excluded.png"),full_page=True)
            page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
            expect(page.locator("#ranked")).to_be_hidden();expect(page.locator("#rankTitle")).to_have_text("")
            assert not requests and not errors and not console and not ctx.cookies()
            assert page.evaluate("""async()=>{try{if(localStorage.length||sessionStorage.length||document.cookie)return false;if((await indexedDB.databases()).length)return false}catch{}return true}""")
            ctx.close()
        ctx=browser.new_context(service_workers="block");page=ctx.new_page()
        html=(ROOT/"local_reviewed_reader.html").read_text()
        ctx.route("**/*",lambda route:route.fulfill(status=200,content_type="text/html",body=html) if route.request.is_navigation_request() else route.abort())
        page.goto("https://hosted.invalid/reader");expect(page.locator("#rankedFile")).to_be_disabled()
        page.locator("#rankedFile").set_input_files(str(ranked));expect(page.locator("#ranked")).to_be_hidden();expect(page.locator("#banner")).to_be_hidden()
        ctx.close()
    print("A-10 TEST archive to reader: bounded navigation, opaque progress, resume, refusal, clear, desktop/mobile screenshots; no network or storage")
if __name__=="__main__":run()
