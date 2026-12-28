"""Opens the live site as a visitor would, at computer and phone size, and
plays a song: the original, both separated tracks, a sonification, the
practice player and a sound of the slowdown experiment. Fails if a sound
doesn't move, a page has an error or the browser refuses something. It only
looks: no password, no new song. For after a release.

    uv run --no-project --with "$(grep -E '^playwright[=<>~!]' "$UV_CONSTRAINT")" python checks/live-site.py [ADDRESS]
"""

import sys

from playwright.sync_api import sync_playwright
from until import until

SITE = sys.argv[1] if len(sys.argv) > 1 else "https://plokkaus.vempai.men"
SIZES = {"computer": {"viewport": {"width": 1280, "height": 900}},
         "phone": {"viewport": {"width": 390, "height": 664}, "is_mobile": True, "has_touch": True}}
SONG = """fetch("/api/index").then(r => r.json()).then(i => i.projects.flatMap(p => p.versions.filter(
  v => v.source && v.drums && v.drumless && v.variants.some(x => x.name === "adtof" && x.files["sonification.ogg"]))
  .map(v => `/p/${p.name}/${v.name}`))[0])"""

with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    for size, options in SIZES.items():
        page = browser.new_context(**options).new_page()
        wrong = []
        page.on("pageerror", lambda e, wrong=wrong: wrong.append(str(e)))
        page.add_init_script("""document.addEventListener("securitypolicyviolation", e =>
          setTimeout(() => { throw Error(`refused: ${e.violatedDirective} ${e.blockedURI}`); }));""")
        page.goto(SITE, timeout=120000)  # it may have to wake up
        page.goto(SITE + page.evaluate(SONG))
        for piece in ("src", "drums", "drumless", "adtof"):
            page.wait_for_selector(f"[data-piece={piece}] practice-audio", state="attached")
            page.evaluate(f"(window.a = document.querySelector('[data-piece={piece}] practice-audio')).play()")
            until(page, "a.currentTime > .5")
            page.evaluate("a.pause()")
        page.locator(".pp-play").locator("visible=true").click()
        until(page, "[...document.querySelectorAll('audio')].some(a => !a.paused && a.currentTime > .5)")
        page.goto(SITE + "/experiments/drum-slowdown")
        until(page, "document.getElementById('player').src")
        page.evaluate("document.getElementById('player').play()")
        until(page, "document.getElementById('player').currentTime > .5")
        assert not wrong, wrong
        print(f"ok  {size}: the pages open and every kind of sound plays", flush=True)
