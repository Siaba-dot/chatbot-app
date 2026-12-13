# Studijos išdėstymo patikra (Playwright, 5 rezoliucijos): puslapis neslenka, pagrindiniai elementai matomi
# (Eksportuoti, peržiūra, laiko juosta, visi įrankiai), zonos nepersidengia, tekstas nenukirptas.
# Naudojimas: pip install playwright && playwright install chromium
#   python web/scripts/ui_check.py http://localhost:5173 <žetonas> <projekto_id>
# (žetonas – iš /api/login; programa paleista: uvicorn api.server:app --port 8000, cd web && npx vite)
import json
from playwright.sync_api import sync_playwright
import sys
BASE, tok, pid = sys.argv[1:4]
JS = r"""() => {
  const R = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x:r.left,y:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}; };
  const vis = r => r && r.w > 0 && r.h > 0 && r.x >= -1 && r.y >= -1 && r.r <= innerWidth + 1 && r.b <= innerHeight + 1;
  const desktop = innerWidth >= 1024;
  const need = {
    'Eksportuoti': R('.s-bar .btn.primary'), 'Peržiūra (kadras)': R('.frame'), 'Laiko juosta': R('.s-timeline'),
    'Pirmas klipas': R('.tl-clip'), 'Mastelis': R('.dropdown-btn'),
    ...(desktop ? { 'Įrankių juosta': R('.s-rail'), 'Nustatymai': R('.s-inspector'), 'Paskutinis įrankis': R('.s-rail .rail-btn:last-of-type'),
                    'Įrankių juostos apačia': R('.rail-foot') } : { 'Įrankiai (apačioje)': R('.s-tabbar') }),
  };
  const problems = [];
  for (const [k, r] of Object.entries(need)) if (!vis(r)) problems.push('nematomas: ' + k + ' ' + JSON.stringify(r));
  const rail = document.querySelector('.s-rail');
  if (desktop && rail.scrollHeight > rail.clientHeight + 1) problems.push(`įrankių juosta slenka (${rail.scrollHeight} > ${rail.clientHeight})`);
  if (document.documentElement.scrollHeight > innerHeight + 1 || document.documentElement.scrollWidth > innerWidth + 1) problems.push('puslapis slenka');
  // zonos nepersidengia
  const zones = desktop ? ['.s-bar', '.s-rail', '.s-stage', '.s-timeline', '.s-inspector'] : ['.s-bar', '.s-stage', '.s-timeline', '.s-tabbar'];
  const zr = zones.map(z => [z, R(z)]);
  for (let i = 0; i < zr.length; i++) for (let j = i + 1; j < zr.length; j++) {
    const [a, A] = zr[i], [b, B] = zr[j];
    const ox = Math.min(A.r, B.r) - Math.max(A.x, B.x), oy = Math.min(A.b, B.b) - Math.max(A.y, B.y);
    if (ox > 1 && oy > 1) problems.push(`persidengia ${a} ir ${b} (${ox.toFixed(0)}×${oy.toFixed(0)})`);
  }
  // kadras neišlenda iš darbo zonos (Pritaikyti)
  const st = R('.stage-canvas'), fr = R('.frame');
  if (fr.x < st.x - 1 || fr.r > st.r + 1 || fr.y < st.y - 1 || fr.b > st.b + 1) problems.push('kadras išlenda iš peržiūros zonos');
  // nukirptas tekstas (be daugtaškio)
  const clipped = [];
  document.querySelectorAll('.studio button, .studio h2, .studio h3, .studio label, .studio .label, .studio .meta, .studio b, .studio span').forEach(e => {
    if (!e.offsetParent || e.closest('[hidden]') || e.closest('[aria-hidden="true"]')) return;
    const cs = getComputedStyle(e);
    if (e.scrollWidth > e.clientWidth + 1 && cs.textOverflow !== 'ellipsis' && cs.overflow !== 'visible' && e.clientWidth > 0) clipped.push((e.className || e.tagName) + ': ' + e.textContent.trim().slice(0, 30));
  });
  if (clipped.length) problems.push('nukirpta: ' + clipped.slice(0, 8).join(' | '));
  return { problems, frame: fr && [Math.round(fr.w), Math.round(fr.h)], stageH: st && Math.round(st.h) };
}"""
sizes = [(1920,1080),(1536,864),(1366,768),(1024,768),(390,844)]
bad = 0
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in sizes:
        ctx = b.new_context(viewport={"width": w, "height": h})
        ctx.add_init_script(f"localStorage.setItem('reels_token', {json.dumps(tok)});")
        pg = ctx.new_page(); pg.goto(f"{BASE}/#/p/{pid}"); pg.wait_for_timeout(3000)
        for tool in (["media", "anims", "sound"] if w >= 1024 else ["media"]):
            if w >= 1024 and tool != "media":
                pg.locator(".s-rail .rail-btn").nth(["media","ai","style","subs","texts","anims","broll","voice","sound","pace","director"].index(tool)).click()
                pg.wait_for_timeout(600)
            r = pg.evaluate(JS)
            bad += len(r["problems"])
            print(f"{w}x{h} {tool:6} kadras {r['frame']} zona {r['stageH']}px –", "OK" if not r["problems"] else r["problems"])
        ctx.close()
    b.close()
print("PROBLEMŲ:", bad)
sys.exit(1 if bad else 0)
