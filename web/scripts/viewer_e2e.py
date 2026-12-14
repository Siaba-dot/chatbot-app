"""Naršyklės patikra (Playwright, Chrome) su vietiniu API :8000 ir vite :5173.
Reikia /tmp/demo/ids.json: {"token": "...", "pid": "...", "pid2": "...", "lf": "..."}. Argumentas – katalogas nuotraukoms."""
import json, sys
from playwright.sync_api import sync_playwright
ids=json.load(open("/tmp/demo/ids.json"))
out=sys.argv[1]
SIZES=[(1920,1080),(1536,864),(1366,768),(1024,768),(390,844)] if len(sys.argv)<3 else [tuple(map(int,s.split("x"))) for s in sys.argv[2].split(",")]
logs=[]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox","--autoplay-policy=no-user-gesture-required"])
    for w,h in SIZES:
        ctx=b.new_context(viewport={"width":w,"height":h},device_scale_factor=1,has_touch=w<600)
        ctx.add_init_script(f"localStorage.setItem('reels_token','{ids['token']}')")
        pg=ctx.new_page()
        pg.on("console", lambda m: logs.append(f"{w}: {m.type}: {m.text}") if m.type in ("error","warning") else None)
        pg.on("pageerror", lambda e: logs.append(f"{w}: PAGEERROR {e}"))
        pg.goto(f"http://localhost:5173/#/p/{ids['pid']}")
        pg.wait_for_selector(".s-bar",timeout=20000)
        pg.wait_for_timeout(800)
        sel = 'button.btn:has-text("Žiūrovo režimas")' if w>=1024 else '.icon-btn[aria-label="Žiūrovo režimas"]'
        pg.click(sel)
        pg.wait_for_selector(".viewer .vissues, .viewer .vai",timeout=90000)
        pg.wait_for_timeout(1200)
        pg.evaluate("document.querySelector('.viewer video').currentTime=1.0")
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{out}/ziurovas_{w}x{h}.jpg",quality=82)
        for key,name in [("Palyginimas","palyginimas"),("Žiūrovo akimis","akimis"),("DI žiūrovas","di")]:
            if w<1024 and name=="palyginimas": continue
            pg.click(f".vtabs button:has-text(\"{key}\")"); pg.wait_for_timeout(1000)
            if name=="palyginimas":
                pg.evaluate("document.querySelector('.viewer video').currentTime=2.0"); pg.wait_for_timeout(800)
            pg.screenshot(path=f"{out}/ziurovas_{name}_{w}x{h}.jpg",quality=82)
        if w in (1920,390):
            pg.click('.vtabs button:has-text("Peržiūra")'); pg.wait_for_timeout(600)
            btn=pg.query_selector('.vissue .btn:has-text("Pataisyti")')
            if btn:
                btn.click(); pg.wait_for_selector(".vba img"); pg.wait_for_timeout(2500)
                pg.screenshot(path=f"{out}/ziurovas_pries_po_{w}x{h}.jpg",quality=82)
                pg.click('.vba .btn:has-text("Atšaukti")')
            pg.click('.vtabs button:has-text("Žiūrovo akimis")'); pg.wait_for_timeout(500)
            pg.click('.switch:has-text("Socialinis srautas")'); pg.wait_for_timeout(1500)
            pg.screenshot(path=f"{out}/ziurovas_srautas_{w}x{h}.jpg",quality=82)
        ctx.close()
    b.close()
print("\n".join(logs) or "no console errors")
