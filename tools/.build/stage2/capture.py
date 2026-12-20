"""Проверка экранов на временной базе в отдельном профиле браузера."""
from pathlib import Path
import sys
import threading
import os

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT/"Stage 2"
sys.path[:0] = [str(ROOT/".local"/"stage2-libs"),str(STAGE/"Прототип")]
from app import Store,server
from playwright.sync_api import sync_playwright

OUT = STAGE/"Макеты"
CHROME = os.getenv("LOCAL_CHROME","/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
OUT.mkdir(exist_ok=True)


def inspect_ui(http):
    origin = "http://"+http.authority
    errors = []
    with sync_playwright() as pw:
        options = {"headless":True, "args":["--disable-background-networking","--disable-sync",
                                           "--disable-component-update","--no-first-run"]}
        if Path(CHROME).is_file():
            options["executable_path"] = CHROME
        browser = pw.chromium.launch(**options)
        ctx = browser.new_context(viewport={"width":1240,"height":820},device_scale_factor=2,
                                  locale="ru-RU", timezone_id="Europe/Moscow")
        ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
        page = ctx.new_page()
        page.set_default_timeout(6500)
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" else None)

        def idle():
            page.locator("main:not([aria-busy]) h1").wait_for()
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        def snap(name):
            idle()
            page.mouse.move(0,0)
            page.wait_for_timeout(185)
            page.screenshot(path=str(OUT/(name+".png")),animations="disabled",full_page=True)
            print(name, page.evaluate("document.documentElement.scrollHeight"))
        def click(s):
            page.locator(s).first.click()
            idle()
        def nav(name):
            click('[data-tab="'+name+'"]')
        def select(r):
            click('[data-source="VG-'+r+'"]')

        page.goto(origin+"/#"+http.token)
        page.locator('[data-game="AZUR"]').wait_for()
        idle()
        assert page.locator(".tile").count()==10
        assert page.locator('[data-game="ORBIT"],[data-game="LUMA"]').count()==0
        assert page.locator(".basis").first.inner_text().endswith("Похожие вкусы")
        snap("01-selection")
        click('[data-game="PORT"]')
        page.locator("#edition").wait_for()
        click('label:has(input[value="5"]) span')
        page.fill("#review","Увлекательное расследование в старом порту.")
        snap("02-rating")
        click("#score-form button")
        page.locator("dialog").wait_for(state="hidden")
        idle()
        assert page.locator('[data-game="PORT"]').count()==0
        nav("library")
        click('[data-game="PORT"]')
        page.locator("#edition").wait_for()
        assert page.locator('input[value="5"]').is_checked()
        click('label:has(input[value="4"]) span')
        click("#score-form button")
        page.locator("dialog").wait_for(state="hidden")
        nav("feed")
        page.select_option("#player","new")
        page.locator(".basis",has_text="По популярности").first.wait_for()
        click('[data-platform="XBOX"]')
        click('[data-platform="PC"]')
        click('[data-platform="PS5"]')
        assert page.locator(".tile").count()==8
        page.locator("#notice").wait_for(state="hidden")
        snap("03-fallback")
        click("#switch")
        select("105")
        assert page.locator("#accept").is_disabled()
        snap("04-guard")
        select("101")
        snap("05-queue")
        click("#accept")
        page.locator("#commit").wait_for()
        snap("06-confirm")
        click("#cancel")
        assert http.store.db.execute("SELECT COUNT(*) FROM imported_reviews").fetchone()[0]==0
        click("#accept")
        click("#commit")
        page.locator("td",has_text="Издание опубликовано").first.wait_for()
        assert page.locator("td",has_text="Администратор").first.evaluate(
            "(td)=>getComputedStyle(td).whiteSpace==='nowrap'")
        assert page.locator(".table-wrap").first.evaluate("(el)=>el.clientWidth>=el.scrollWidth")
        assert http.store.card("new","SKY")["reviews"]==["Отличная одиночная кампания."]
        snap("07-log")
        nav("reports")
        snap("08-reports")
        page.fill("#start","2026-12-01")
        click("#period button")
        page.select_option("#report-type","votes")
        assert page.locator(".report-grid article:visible").count()==1
        nav("edit")
        click('[data-edit="ION-PC"]')
        page.locator("#visible").uncheck()
        click("#edit-form button")
        page.locator("dialog").wait_for(state="hidden")
        assert not any(e["code"]=="ION-PC" for e in http.store.catalog())
        page.set_viewport_size({"width":390,"height":844})
        nav("queue")
        select("108")
        assert page.locator("#accept").is_disabled()
        click("#switch")
        page.locator(".tile").first.wait_for()
        idle()
        click(".tile")
        page.locator("#edition").wait_for()
        assert page.evaluate("document.querySelector('dialog').scrollWidth<=innerWidth")
        click("#close")
        page2=ctx.new_page()
        page2.goto(origin+"/")
        page2.locator(".tile").first.wait_for()
        assert not page2.locator("#switch").is_visible()
        assert page2.evaluate("""async()=> (await fetch("/api/admin",{
            method:"POST",headers:{"Content-Type":"application/json"},body:"{}"})).status""")==403
        assert not errors, errors
        browser.close()
        print("OK: desktop / mobile / gate / roles")


if __name__ == "__main__":
    db = Store()
    with server(db,0) as http:
        db.queue()
        thread=threading.Thread(target=http.serve_forever,daemon=True)
        thread.start()
        try:
            inspect_ui(http)
        finally:
            http.shutdown()
    db.db.close()
