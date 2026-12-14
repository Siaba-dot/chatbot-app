"""Naršyklės patikra (Playwright, Chrome) su vietiniu API :8000 ir vite :5173.
Reikia /tmp/demo/ids.json: {"token": "...", "pid": "...", "pid2": "...", "lf": "..."}. Argumentas – katalogas nuotraukoms."""
import json, sys
from playwright.sync_api import sync_playwright
ids=json.load(open("/tmp/demo/ids.json")); T=ids["token"]; out=sys.argv[1]; res={}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    for w,h in [(1366,768),(390,844)]:
        ctx=b.new_context(viewport={"width":w,"height":h}); ctx.add_init_script(f"localStorage.setItem('reels_token','{T}')")
        pg=ctx.new_page(); errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://localhost:5173/#/iskarpos/{ids['lf']}"); pg.wait_for_selector(".lf-context"); pg.wait_for_timeout(800)
        pg.screenshot(path=f"{out}/konteksto_patikra_{w}x{h}.jpg",quality=82, full_page=True)
        if w==1366:
            before=pg.inner_text(".lf-item:nth-child(2) .lf-body .hint")
            pg.click('.lf-item:nth-child(2) .btn:has-text("Praplėsti")'); pg.wait_for_timeout(1500)
            res["adjust"]=(before, pg.inner_text(".lf-item:nth-child(2) .lf-body .hint"), pg.inner_text(".lf-item:nth-child(2) .lf-context"))
            pg.screenshot(path=f"{out}/konteksto_patikra_praplesta_{w}x{h}.jpg",quality=82, full_page=True)
        pg.goto(f"http://localhost:5173/#/p/{ids['pid']}"); pg.wait_for_selector(".s-bar"); pg.wait_for_timeout(500)
        if w>=1024: pg.click('.rail-btn[aria-label="Medžiaga"]')
        pg.click('.s-bar .btn:has-text("Eksportuoti")'); pg.wait_for_timeout(800)
        pg.click('.preflight .btn:has-text("Patikrinti")') if pg.query_selector('.preflight .btn:has-text("Patikrinti video")') else None
        pg.wait_for_timeout(6000)
        pg.evaluate("document.querySelector('.insp-body') && document.querySelector('.insp-body').scrollTo(0, 99999)")
        pg.wait_for_timeout(500)
        pg.screenshot(path=f"{out}/korekcija_{w}x{h}.jpg",quality=82)
        res[f"autofix_{w}"]=pg.inner_text(".autofix") if pg.query_selector(".autofix") else None
        pg.goto("http://localhost:5173/#/islaidos"); pg.wait_for_selector(".spending"); pg.wait_for_timeout(800)
        pg.screenshot(path=f"{out}/islaidos_{w}x{h}.jpg",quality=82)
        res[f"errs_{w}"]=errs
        ctx.close()
    b.close()
print(json.dumps(res, ensure_ascii=False, indent=1))
