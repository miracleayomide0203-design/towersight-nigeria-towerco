"""Capture each dashboard page: full-page 3840-px PNG (reports/dashboard_4k) and a 4:5 LinkedIn PNG
(reports/linkedin_pngs, 2160x2700, whole page fitted), plus a phone check.  Run: python -m src.capture"""
import asyncio
from PIL import Image
from playwright.async_api import async_playwright
from src import config as C
PAGES = [("exec", "01_command_centre"), ("league", "02_site_league"), ("energy", "03_energy_diesel"), ("fuel", "04_fuel_integrity"), ("sla", "05_uptime_sla"),
         ("outages", "06_outages_security"), ("tenancy", "07_tenancy_revenue"), ("board", "08_board_cash"), ("solar", "09_solar_roi"), ("predict", "10_predictive_risk")]
FIX = ".side{height:auto!important;position:static!important;align-self:start}"
TW, TH = 2160, 2700
async def main():
    o4, oli = C.OUT / "dashboard_4k", C.OUT / "linkedin_pngs"; o4.mkdir(exist_ok=True); oli.mkdir(exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        errs = []
        pg = await b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=3840 / 1440); pg.on("pageerror", lambda e: errs.append(str(e)))
        for h, name in PAGES:
            await pg.goto(f"file://{C.WEB}/index.html#{h}"); await pg.add_style_tag(content=FIX); await pg.wait_for_timeout(800)
            await pg.screenshot(path=str(o4 / f"{name}.png"), full_page=True)
        for h, name in PAGES:
            best = None
            for w in range(1280, 2401, 80):
                q = await b.new_page(viewport={"width": w, "height": 900}); await q.goto(f"file://{C.WEB}/index.html#{h}"); await q.add_style_tag(content=FIX); await q.wait_for_timeout(400)
                ht = await q.evaluate("document.documentElement.scrollHeight"); await q.close()
                sc = abs(ht / w - TH / TW)
                if best is None or sc < best[0]: best = (sc, w, ht)
            _, w, ht = best
            q = await b.new_page(viewport={"width": w, "height": ht}, device_scale_factor=min(TW / w, TH / ht))
            await q.goto(f"file://{C.WEB}/index.html#{h}"); await q.add_style_tag(content=FIX); await q.wait_for_timeout(900)
            tmp = oli / f"_{name}.png"; await q.screenshot(path=str(tmp), full_page=True); await q.close()
            im = Image.open(tmp).convert("RGB"); im.thumbnail((TW, TH), Image.LANCZOS)
            cv = Image.new("RGB", (TW, TH), (245, 239, 252)); cv.paste(im, ((TW - im.width) // 2, (TH - im.height) // 2)); cv.save(oli / f"{name}.png"); tmp.unlink()
        ph = await b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        await ph.goto(f"file://{C.WEB}/index.html#fuel"); await ph.wait_for_timeout(700); await ph.screenshot(path=str(C.FIG / "mobile_check.png"))
        print("errors", errs, "| phone width", await ph.evaluate("document.documentElement.scrollWidth"))
        await b.close()
asyncio.run(main())
