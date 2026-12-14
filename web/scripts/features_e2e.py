# Naujų funkcijų E2E patikra naršyklėje (Playwright): studijos atmintis, „Mano stilius“, patikra prieš publikuojant,
# ilgas video → keli Reels. Paleidžiama prieš PR rankiniu būdu (CI jos nevykdo – reikia veikiančio serverio).
# Naudojimas: pip install playwright
#   python web/scripts/features_e2e.py http://localhost:5173 <žetonas> <projekto_su_galutiniu_video_id> <ilgo_video_projekto_id>
# Projektas turi turėti sukurtą galutinį video su titrais „Apačioje“ (kad patikra rastų pataisomą problemą).
import sys

from playwright.sync_api import sync_playwright

BASE, TOKEN, PID, LONG = sys.argv[1:5]
CHROME = "/usr/bin/google-chrome"
fails = []


def check(cond, what):
    print(("OK   " if cond else "KLAIDA ") + what)
    if not cond:
        fails.append(what)


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 1366, "height": 768})
    ctx.add_init_script(f"localStorage.setItem('reels_token', '{TOKEN}')")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))

    # 1. Studijos atmintis: įrašyti pataisymą ir taisyklę per formą
    pg.goto(BASE + "/#/atmintis")
    pg.wait_for_selector(".mem-section")
    pg.fill("#mem-wrong", "kvantas")
    pg.fill("#mem-right", "Kvantas")
    pg.click(".mem-form button[type=submit]")
    pg.wait_for_selector("text=Įrašyta į žodyną")
    check(pg.locator(".mem-pair b", has_text="Kvantas").count() == 1, "atmintis: pataisymas įrašytas ir rodomas")
    pg.fill("#mem-rule", "Titrai visada balti")
    pg.click(".mem-form.one button[type=submit]")
    pg.wait_for_selector(".mem-rule:has-text('Titrai visada balti')")
    check(True, "atmintis: taisyklė įrašyta")

    # 2. „Mano stilius“ iš studijos
    pg.goto(BASE + f"/#/p/{PID}")
    pg.wait_for_selector(".s-bar .btn.primary")
    pg.click(".s-rail button:has-text('Stilius')")
    btn = pg.locator("button:has-text('Išsaugoti kaip mano stilių')")
    btn.scroll_into_view_if_needed()
    btn.click()
    pg.wait_for_selector("text=Stilius įsimintas")
    check(True, "stilius: išsaugotas iš studijos")

    # 3. Patikra prieš publikuojant: paleisti, pataisyti titrų vietą -> video pasensta
    pg.click(".s-bar .btn.primary")
    pg.wait_for_selector(".preflight")
    run = pg.locator(".preflight button:has-text('Patikrinti video'), .preflight button:has-text('Tikrinti dar kartą')").first
    run.click()
    pg.wait_for_selector(".pf-summary")
    item = pg.locator(".pf-item:has-text('Titrai patenka')")
    check(item.count() == 1, "patikra: rado titrus po programėlės užrašais")
    if item.count():
        item.locator("button:has-text('Pataisyti')").click()
        pg.wait_for_selector("text=Atnaujinkite vaizdo įrašą", timeout=15000)
        check(True, "patikra: pataisymas pritaikytas, video pažymėtas pasenusiu")

    # 4. Ilgas video: pasiūlymai rodomi, peržiūra groja
    pg.goto(BASE + f"/#/iskarpos/{LONG}")
    pg.wait_for_selector(".lf-item")
    check(pg.locator(".lf-item").count() >= 1, "iškarpos: pasiūlymai rodomi")
    pg.locator(".lf-item button:has-text('Peržiūrėti')").first.click()
    pg.wait_for_timeout(2500)
    t = pg.evaluate("() => document.querySelector('.lf-player video').currentTime")
    check(t > 0, f"iškarpos: peržiūra groja nuo atkarpos pradžios ({t:.1f} s)")
    check(not errors, "naršyklėje nėra JavaScript klaidų: " + "; ".join(errors[:3]))
    b.close()

print("\nKLAIDŲ:", len(fails))
sys.exit(1 if fails else 0)
