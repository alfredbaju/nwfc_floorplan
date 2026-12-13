"""Screenshots of the running app for the Phase 2 report appendix (phase2/screenshots/).

    streamlit run app.py --server.headless true --server.port 8765     # in another terminal
    python experiments/appendix_screenshots.py http://localhost:8765   # needs playwright + chromium (not project dependencies)

Takes the first-load page, a 2-floor building in each of the five themes, the compare view, a refused mix with its
alternatives, a share link, and saves the JSON, PDF and SVG exports of the building. Every picture is listed in
phase2/screenshots/MANIFEST.md with the request, the seed and the share code that reproduces it. Nothing here touches a
Phase 1 file.
"""
from __future__ import annotations

import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e_browser_check as e   # noqa: E402  (its helpers drive the page; URL comes from argv[1])
from playwright.sync_api import sync_playwright   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "phase2", "screenshots")
EXPORTS = os.path.join(OUT, "exports")
os.makedirs(EXPORTS, exist_ok=True)
rows = []


def shot(pg, name, what, request="", seed="", code=""):
    # wait until the page is fully drawn (Streamlit shows grey placeholders while a section is still loading)
    try:
        pg.wait_for_function("()=>!document.querySelector('[data-testid=stSkeleton]') && !document.querySelector('[data-testid=stStatusWidget]')", timeout=30000)
    except Exception:   # noqa: BLE001
        pass
    time.sleep(2.5)
    path = os.path.join(OUT, name)
    pg.screenshot(path=path, full_page=True)
    rows.append((name, what, request, seed, code))
    print("saved", name, flush=True)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = e.open_app(browser)
        shot(pg, "01_first_load_default_theme.png", "First load, default dark theme (Midnight Indigo)")

        # a 2-floor building from a typed seed, so the picture can be reproduced
        pg.get_by_text("Control exact room counts").click()
        e.settle(pg)
        e.set_floors(pg, 2)
        e.exact_counts(pg, beds=3, baths=3, balconies=1)
        pg.get_by_text("Specific", exact=True).click()
        e.settle(pg)
        box = pg.get_by_label("Seed value")
        box.fill("4242")
        box.press("Enter")
        e.settle(pg)
        dt, code = e.generate(pg, previous=e.share_code(pg))
        request = "2 floors, 3 bedrooms, 3 bathrooms, 1 kitchen, 1 balcony"
        shot(pg, "02_two_floor_result.png", f"A 2-floor building, generated in {dt:.1f} s", request, "4242", code)

        # the five themes on the same building
        sel = pg.locator("[data-testid=stSidebar]").get_by_role("combobox").first
        for i, name in enumerate(["Midnight Indigo", "Deep Forest", "Plum Ember", "Ivory Sage", "Seashell Rose"], start=1):
            sel.scroll_into_view_if_needed()
            sel.click()
            pg.get_by_role("option", name=re.compile(name)).click()
            e.settle(pg)
            shot(pg, f"03_theme_{i}_{name.lower().replace(' ', '_')}.png", f"Theme {name}, same building", request, "4242", code)

        # exports of that building
        for label, pattern in (("building.json", r"building as JSON"), ("floors.pdf", r"all floors as PDF"), ("floor1.svg", r"Floor 1 as SVG")):
            path = e.download(pg, pattern, EXPORTS)
            target = os.path.join(EXPORTS, label)
            if os.path.abspath(path) != os.path.abspath(target):
                os.replace(path, target)
            rows.append((f"exports/{label}", "Export of the same building", request, "4242", code))
            print("saved exports/" + label, flush=True)

        # share link
        link = e.open_app(browser, f"{e.URL}/?code={code}")
        time.sleep(4)
        e.settle(link)
        shot(link, "04_share_link_opens_the_same_building.png", "Opening the share link rebuilds the building", request, "from code", code)
        link.close()
        pg.close()

        # compare view (best of 3)
        pg5 = e.open_app(browser)
        pg5.get_by_text("Control exact room counts").click()
        e.settle(pg5)
        best = pg5.locator("[data-testid=stSidebar] [data-testid=stSlider] input[type=range]").nth(1)
        best.focus()
        for _ in range(2):
            best.press("ArrowRight")
        e.settle(pg5)
        dt, code5 = e.generate(pg5)
        shot(pg5, "05_compare_view_best_of_three.png", f"Compare view, best of 3, generated in {dt:.1f} s",
             "defaults, best of 3 candidates", "random", code5 or "")
        pg5.close()

        # a refused mix and its one-click alternatives
        pg3 = e.open_app(browser)
        pg3.get_by_text("Control exact room counts").click()
        e.settle(pg3)
        e.set_floors(pg3, 3)
        e.exact_counts(pg3, beds=1, baths=2)
        kit = pg3.get_by_label(re.compile(r"^Kitchens")).first
        kit.fill("2")
        kit.press("Enter")
        e.settle(pg3)
        shot(pg3, "06_refused_mix_with_alternatives.png", "A request outside the supported set: Generate is disabled, alternatives offered",
             "3 floors, 1 bedroom, 2 bathrooms, 2 kitchens", "-", "-")
        pg3.close()
        browser.close()

    with open(os.path.join(OUT, "MANIFEST.md"), "w") as fh:
        fh.write("# Phase 2 screenshots and exports\n\nTaken by `experiments/appendix_screenshots.py` on "
                 + time.strftime("%Y-%m-%d") + " against the app at " + e.URL + ".\n"
                 "A building with a typed seed and the share code can be rebuilt exactly (`?code=<share code>`).\n\n"
                 "| file | what it shows | request | seed | share code |\n|---|---|---|---|---|\n")
        for r in rows:
            fh.write("| " + " | ".join(str(x) for x in r) + " |\n")
    print("MANIFEST written; screenshots:", len(rows))


if __name__ == "__main__":
    main()
