"""End-to-end check of the Streamlit app in a real browser (headless Chromium).

    streamlit run app.py --server.headless true --server.port 8765     # in another terminal
    python experiments/e2e_browser_check.py http://localhost:8765       # needs: pip install playwright; playwright install chromium

Playwright is NOT a project dependency (the unit and AppTest suites do not need it); this script is the manual
"does it work in a real browser" check. It exits 0 only if every check passes, and prints one line per check.

Checks: first load without errors; a random-mode generation; a typed-seed generation twice gives the same share code
and the same JSON; the PDF, SVG and JSON downloads are valid and agree with the request; a share code typed back
in reproduces the building; a refused mix disables the button and offers alternatives that work; all five themes
render without errors; best-of-N shows the compare view; three browsers generating at once all finish within the
60 s limit.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.dom.minidom

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"
LIMIT = 60.0
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def settle(pg, timeout=90000):
    time.sleep(1.0)
    pg.wait_for_function("()=>!document.querySelector('[data-stale=true]') && !document.querySelector('[data-testid=stStatusWidget]')",
                         timeout=timeout)


def no_exception(pg):
    return pg.locator("[data-testid=stException]").count() == 0


def open_app(browser, url=None):
    pg = browser.new_page(viewport={"width": 1500, "height": 2200}, accept_downloads=True)
    pg.goto(url or URL)
    pg.wait_for_selector("[data-testid=stSidebar]", timeout=60000)
    time.sleep(2.5)
    return pg


def share_code(pg):
    loc = pg.locator("[data-testid=stCode]")
    return loc.first.inner_text().strip() if loc.count() else None


def generate(pg, previous=None, timeout=75000):
    """Click Generate and wait for a new share code (or a message); return (seconds, code)."""
    t = time.time()
    pg.get_by_role("button", name="Generate Floor Plan").click()
    pg.wait_for_function(
        "(prev)=>{const c=document.querySelector('[data-testid=stCode]');"
        "const e=[...document.querySelectorAll('[data-testid=stAlertContainer]')].some(a=>a.innerText.includes('No new layout'));"
        "return ((c && c.innerText.trim()!==prev)||e) && !document.querySelector('[data-testid=stStatusWidget]')}",
        arg=previous or "", timeout=timeout)
    return time.time() - t, share_code(pg)


def exact_counts(pg, floors=None, beds=None, baths=None, balconies=None):
    if not pg.get_by_text("Bedrooms").count():
        pg.get_by_text("Control exact room counts").click()
        settle(pg)
    nums = pg.locator("[data-testid=stNumberInput] input")

    def put(label, value):
        box = pg.get_by_label(re.compile(rf"^{label}")).first
        box.fill(str(value))
        box.press("Enter")
        settle(pg)
    if beds is not None:
        put("Bedrooms", beds)
    if baths is not None:
        put("Bathrooms", baths)
    if balconies is not None:
        put("Balconies", balconies)
    return nums


def set_floors(pg, n):
    slider = pg.locator("[data-testid=stSlider] input[type=range]").first
    slider.focus()
    cur = int(slider.input_value())
    key = "ArrowRight" if n > cur else "ArrowLeft"
    for _ in range(abs(n - cur)):
        slider.press(key)
    settle(pg)


def download(pg, name_re, tmp):
    with pg.expect_download(timeout=90000) as info:
        pg.get_by_role("button", name=re.compile(name_re)).first.click()
    d = info.value
    path = os.path.join(tmp, d.suggested_filename)
    d.save_as(path)
    return path


def worker():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = open_app(b)
        page.get_by_text("Control exact room counts").click()
        settle(page)
        set_floors(page, 3)
        exact_counts(page, beds=6, baths=6)
        try:
            dt, code = generate(page, timeout=90000)
            print(json.dumps([dt, code]))
        except Exception:   # noqa: BLE001  (say what the page showed instead of a plan)
            texts = [t.strip()[:160] for t in page.locator("[data-testid=stAlert]").all_inner_texts()]
            print(json.dumps([None, "page showed: " + " | ".join(texts)]))
        b.close()


def main():
    tmp = tempfile.mkdtemp(prefix="nwfc_e2e_")
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # 1. first load
        pg = open_app(browser)
        check("first load: no exception, sidebar and Generate button present",
              no_exception(pg) and pg.get_by_role("button", name="Generate Floor Plan").count() == 1)

        # 2. random mode
        dt, code = generate(pg)
        check("random mode: a plan and a share code appear within the limit", code and code.startswith("NWFC1-") and dt < LIMIT,
              f"{dt:.1f} s, {code}")
        try:   # the image can arrive a moment after the share code
            pg.wait_for_selector("[data-testid=stImage] img", timeout=15000)
            shown = True
        except Exception:   # noqa: BLE001
            shown = False
        check("random mode: plan image shown, no exception", shown and no_exception(pg))
        dt2, code2 = generate(pg, code)
        check("random mode: a second click gives a different layout", code2 and code2 != code, f"{code} -> {code2}")

        # 3. typed seed twice (two separate browser pages), 2 floors, exact counts
        def typed(page):
            page.get_by_text("Control exact room counts").click()
            settle(page)
            set_floors(page, 2)
            exact_counts(page, beds=3, baths=3, balconies=1)
            page.get_by_text("Specific", exact=True).click()
            settle(page)
            seed_box = page.get_by_label("Seed value")
            seed_box.fill("4242")
            seed_box.press("Enter")
            settle(page)
            return generate(page, previous=share_code(page))
        dt, c1 = typed(pg)
        j1 = download(pg, r"building as JSON", tmp)
        pg_b = open_app(browser)
        dt, c2 = typed(pg_b)
        j2 = download(pg_b, r"building as JSON", tmp + "/")
        pg_b.close()
        a, b = json.load(open(j1)), json.load(open(j2))
        check("typed seed: same request and seed gives the same share code", c1 == c2 and c1, f"{c1} / {c2}")
        check("typed seed: the two JSON buildings are identical", a["floors"] == b["floors"])

        # 4. downloads agree with the request
        check("JSON: 2 floors, the requested room counts, schematic notice",
              len(a["floors"]) == 2 and a["request"]["room_counts"].get("BED") == 3 and "schematic" in a["notice"].lower(),
              str(a["request"]["room_counts"]))
        rooms = {}
        for fl in a["floors"]:
            for r in fl["rooms"]:
                rooms[r["type"]] = rooms.get(r["type"], 0) + 1
        check("JSON: counted rooms equal the request (3 bedrooms, 3 bathrooms, 1 kitchen, 1 balcony)",
              rooms.get("BED") == 3 and rooms.get("BATH") == 3 and rooms.get("KIT") == 1 and rooms.get("BALC") == 1, str(rooms))
        pdf = download(pg, r"all floors as PDF", tmp)
        info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
        pages = int(re.search(r"Pages:\s+(\d+)", info).group(1)) if "Pages" in info else -1
        text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
        check("PDF: valid, one page per floor, names the rooms",
              open(pdf, "rb").read(5) == b"%PDF-" and pages == 2 and ("Bedroom" in text or "BED" in text), f"{pages} pages")
        svg = download(pg, r"Floor 1 as SVG", tmp)
        try:
            doc = xml.dom.minidom.parse(svg)
            ok = doc.documentElement.tagName == "svg"
        except Exception:
            ok = False
        check("SVG: well-formed <svg> document", ok)

        # 5. share code round trip through a link
        link = f"{URL}/?code={c1}"
        pg2 = open_app(browser, link)
        time.sleep(4)
        settle(pg2)
        check("share link: opening ?code= shows the same code", share_code(pg2) == c1, str(share_code(pg2)))
        j3 = download(pg2, r"building as JSON", tmp + "//")
        check("share link: the rebuilt building equals the original", json.load(open(j3))["floors"] == a["floors"])
        pg2.close()

        # 6. refused mix: button disabled, alternatives offered and working
        pg3 = open_app(browser)
        pg3.get_by_text("Control exact room counts").click()
        settle(pg3)
        set_floors(pg3, 3)
        exact_counts(pg3, beds=1, baths=2)
        # two kitchens with one bedroom is on the refused list
        kit = pg3.get_by_label(re.compile(r"^Kitchens")).first
        kit.fill("2")
        kit.press("Enter")
        settle(pg3)
        btn = pg3.get_by_role("button", name="Generate Floor Plan")
        disabled = btn.is_disabled()
        alt = pg3.get_by_role("button", name=re.compile(r"^Try "))
        check("refused mix: Generate is disabled and an explanation with alternatives is shown",
              disabled and alt.count() >= 1, f"{alt.count()} alternatives")
        if alt.count():
            alt.first.click()
            settle(pg3)
            check("refused mix: clicking an alternative enables Generate", not pg3.get_by_role("button", name="Generate Floor Plan").is_disabled())
        pg3.close()

        # 7. themes
        pg4 = open_app(browser)
        generate(pg4)
        bgs, ok = set(), True
        sel = pg4.locator("[data-testid=stSidebar]").get_by_role("combobox").first
        names = ["Midnight Indigo", "Deep Forest", "Plum Ember", "Ivory Sage", "Seashell Rose"]
        for nm in names:
            sel.scroll_into_view_if_needed()
            sel.click()
            pg4.get_by_role("option", name=re.compile(nm)).click()
            settle(pg4)
            bg = pg4.evaluate("getComputedStyle(document.querySelector('[data-testid=stApp]')).backgroundColor")
            bgs.add(bg)
            ok = ok and no_exception(pg4) and pg4.locator("[data-testid=stImage] img").count() >= 1
        check("themes: five themes render the plan without errors and with different backgrounds", ok and len(bgs) == 5, f"{len(bgs)} backgrounds")
        pg4.close()

        # 7b. a one-floor house may have several living rooms (1 to 4); every room count has a minimum of one
        pg6 = open_app(browser)
        pg6.get_by_text("Control exact room counts").click()
        settle(pg6)
        exact_counts(pg6, beds=3, baths=2)
        liv = pg6.get_by_label(re.compile(r"^Living rooms")).first
        liv.fill("3")
        liv.press("Enter")
        settle(pg6)
        dt6, code6 = generate(pg6)
        j6 = download(pg6, r"building as JSON", tmp)
        rooms6 = {}
        for fl in json.load(open(j6))["floors"]:
            for r in fl["rooms"]:
                rooms6[r["type"]] = rooms6.get(r["type"], 0) + 1
        check("one floor, 3 living rooms: the plan has 3 living rooms and a share code", rooms6.get("LIV") == 3 and code6 and code6.startswith("NWFC1-"),
              f"{dt6:.1f} s, {rooms6.get('LIV')} living rooms")
        mins = pg6.evaluate("[...document.querySelectorAll('[data-testid=stNumberInput] input')].filter(i=>/Bedrooms|Bathrooms|Kitchens/.test(i.getAttribute('aria-label')||'')).map(i=>i.getAttribute('min'))")
        check("bedrooms, bathrooms and kitchens cannot be set below 1", len(mins) == 3 and all(m == "1" for m in mins), str(mins))
        pg6.close()

        # 8. compare view
        pg5 = open_app(browser)
        pg5.get_by_text("Control exact room counts").click()
        settle(pg5)
        best = pg5.locator("[data-testid=stSidebar] [data-testid=stSlider] input[type=range]").nth(1)
        best.focus()
        for _ in range(2):
            best.press("ArrowRight")
        settle(pg5)
        generate(pg5)
        check("best-of-N: compare view with 'Show this one' buttons", pg5.get_by_role("button", name="Show this one").count() >= 2 and no_exception(pg5),
              f"{pg5.get_by_role('button', name='Show this one').count()} candidates")
        pg5.close()

        # 9. three browsers at once (three separate processes: the Playwright sync API is not thread-safe)
        t0 = time.time()
        procs = [subprocess.Popen([sys.executable, __file__, URL, "--worker"], stdout=subprocess.PIPE, text=True) for _ in range(3)]
        outs = [pr.communicate()[0].strip().splitlines()[-1:] for pr in procs]
        times, errs = [], []
        for o in outs:
            try:
                dt, code = json.loads(o[0])
                times.append((dt, code))
            except Exception:  # noqa: BLE001
                errs.append(str(o)[:100])
        worst = 999 if any(t is None for t, _ in times) else max((t for t, _ in times), default=999)
        check("three browsers generating 3-floor 6/6 buildings at once: all finish within 60 s",
              not errs and len(times) == 3 and worst < LIMIT and all(c for _, c in times),
              f"click-to-page {[round(t, 1) if t is not None else c for t, c in times]} {errs}")
        browser.close()
    failed = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed" + (f"; FAILED: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker()
    else:
        sys.exit(main())
