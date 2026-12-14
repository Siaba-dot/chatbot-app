"""Naršyklės patikra (Playwright, Chrome) su vietiniu API :8000 ir vite :5173.
Reikia /tmp/demo/ids.json: {"token": "...", "pid": "...", "pid2": "...", "lf": "..."}. Argumentas – katalogas nuotraukoms."""
import json, sys
from playwright.sync_api import sync_playwright
ids=json.load(open("/tmp/demo/ids.json")); T=ids["token"]; out=sys.argv[1]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    ctx=b.new_context(viewport={"width":1366,"height":768}); ctx.add_init_script(f"localStorage.setItem('reels_token','{T}')")
    pg=ctx.new_page(); pg.goto(f"http://localhost:5173/#/p/{ids['pid']}"); pg.wait_for_selector(".s-bar")
    pg.click('.s-bar .btn:has-text("Eksportuoti")'); pg.wait_for_selector('.autofix .btn:has-text("Pataisyti automatiškai")',timeout=30000)
    pg.click('.autofix .btn:has-text("Pataisyti automatiškai")')
    pg.wait_for_timeout(4000); pg.evaluate("document.querySelector('.insp-body').scrollTo(0,99999)")
    pg.screenshot(path=f"{out}/korekcija_vyksta_1366x768.jpg",quality=82)
    pg.wait_for_selector(".af-score",timeout=600000); pg.wait_for_timeout(800)
    pg.evaluate("document.querySelector('.autofix').scrollIntoView()")
    pg.screenshot(path=f"{out}/korekcija_ataskaita_1366x768.jpg",quality=82)
    print(pg.inner_text(".autofix"))
    b.close()
