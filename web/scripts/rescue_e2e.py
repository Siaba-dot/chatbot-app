"""Naršyklės patikra (Playwright, Chrome) su vietiniu API :8000 ir vite :5173.
Reikia /tmp/demo/ids.json: {"token": "...", "pid": "...", "pid2": "...", "lf": "..."}. Argumentas – katalogas nuotraukoms."""
import json, os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
ids=json.load(open("/tmp/demo/ids.json")); T=ids["token"]; PID=ids["pid2"]; out=sys.argv[1]
def call(path, method="GET", body=None):
    r=urllib.request.Request("http://localhost:8000/api"+path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization":"Bearer "+T, **({"Content-Type":"application/json"} if body is not None else {})})
    return json.load(urllib.request.urlopen(r))
def restart():
    subprocess.run("pkill -9 -f 'uvicorn api.server:app --port 8000'", shell=True)
    time.sleep(1)
    subprocess.Popen("REELS_DATA_DIR=/tmp/reelsdata nohup uvicorn api.server:app --port 8000 > /tmp/uvicorn.log 2>&1 &", shell=True, cwd="/home/claude/chatbot-app")
    for _ in range(40):
        try: urllib.request.urlopen("http://localhost:8000/api/viewer/platforms"); 
        except urllib.error.HTTPError: return
        except Exception: time.sleep(0.5)
res={}
# 1) serveris nukrenta vykstant video kūrimui
j=call(f"/projects/{PID}/render","POST",{"quick":False})
for _ in range(120):
    s=call("/jobs/"+j["id"]); 
    if s["status"]=="running" and s["progress"]>0.15: break
    time.sleep(0.5)
res["before_kill"]=(s["status"], round(s["progress"],2), s.get("message"))
restart()
last=call(f"/projects/{PID}/jobs/last")["job"]
res["after_restart"]=(last["status"], last["diagnosis"]["stage_title"], last["diagnosis"]["saved"], last["diagnosis"]["can_resume"])
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    for w,h in [(390,844),(1366,768)]:
        ctx=b.new_context(viewport={"width":w,"height":h}); ctx.add_init_script(f"localStorage.setItem('reels_token','{T}')")
        pg=ctx.new_page(); pg.goto(f"http://localhost:5173/#/p/{PID}"); pg.wait_for_selector(".rescue-banner",timeout=20000); pg.wait_for_timeout(500)
        pg.screenshot(path=f"{out}/nutrukes_darbas_{w}x{h}.jpg",quality=82)
        if w==390: ctx.close(); continue
        pg.click('.rescue-banner .btn:has-text("Tęsti")')
        pg.wait_for_selector(".job-chip",timeout=10000); pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{out}/tesiama_{w}x{h}.jpg",quality=82)
        pg.wait_for_selector(".job-chip",state="detached",timeout=300000)
        res["resumed_final"]=bool(call(f"/projects/{PID}")["outputs"].get("final"))
        # 2) atsijungia internetas: pakeitimas lieka įrenginyje ir išsiunčiamas grįžus ryšiui
        pg.click('.rail-btn[aria-label="Titrai"]'); pg.wait_for_timeout(500)
        ctx.set_offline(True)
        pg.evaluate("window.dispatchEvent(new Event('offline'))")
        sw=pg.query_selector('.s-inspector .switch'); sw.click(); pg.wait_for_timeout(1500)
        res["offline_state"]=pg.inner_text(".save-state")
        res["local_backup"]=pg.evaluate(f"localStorage.getItem('pending_{PID}')")
        pg.screenshot(path=f"{out}/be_rysio_{w}x{h}.jpg",quality=82)
        ctx.set_offline(False); pg.evaluate("window.dispatchEvent(new Event('online'))"); pg.wait_for_timeout(2500)
        res["online_state"]=pg.inner_text(".save-state"); res["local_after"]=pg.evaluate(f"localStorage.getItem('pending_{PID}')")
        # 3) versijų istorija
        pg.click(".s-bar .avatar"); pg.click('.menu-item:has-text("Versijų istorija")'); pg.wait_for_selector(".rd-list li"); pg.wait_for_timeout(600)
        res["versions"]=len(pg.query_selector_all(".rd-list li"))
        pg.screenshot(path=f"{out}/versijos_{w}x{h}.jpg",quality=82)
        ctx.close()
    b.close()
print(json.dumps(res, ensure_ascii=False, indent=1))
