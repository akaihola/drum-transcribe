"""The phone flow in an iPhone-sized Chromium (390 × 664 points, touch):
the front page's one field, picking a file, invite links and the used-up
allowance. With --shots DIR it saves a screenshot of each screen there.

    uv run --with "$(grep -E '^playwright[=<>~!]' "$UV_CONSTRAINT")" python checks/phone-flow.py [--shots DIR]
"""

import os
import sys
import tempfile
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

from drum_transcribe import gate, serve

INVITE = "bodaki-fesupa-lomira-tavedo"
os.environ.update(CREATE_PASSWORDS=gate.hash_password(INVITE) + ":5",
                  TOKEN_SECRET="s3cret", THROTTLE_MAX="3")
gate.keep = gate.forget = lambda *a: None  # no bucket
serve.start_version_job = lambda *a, **k: None  # no pipeline
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
PHONE = {"viewport": {"width": 390, "height": 664}, "device_scale_factor": 2,
         "is_mobile": True, "has_touch": True}

root = Path(tempfile.mkdtemp())
httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(serve.AppHandler, root=root))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
app = f"http://localhost:{httpd.server_port}"  # Secure cookies work on localhost


def shot(page, name: str) -> None:
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=SHOTS / f"{name}.png")


def note(page) -> str:
    page.wait_for_selector("form.create .allowance:not([hidden])")
    return " ".join(page.text_content("form.create .allowance").split())


def front_page(browser):
    page = browser.new_context(**PHONE).new_page()
    page.goto(app + "/")
    assert "3 songs left for everyone" in note(page), note(page)
    for name in ("project", "version", "password"):
        assert not page.is_visible(f"input[name={name}]"), f"{name} field on show"
    small = page.evaluate("""[...document.querySelectorAll('form.create :is(button, input)')]
      .filter(e => e.offsetParent && e.type !== 'checkbox' && e.getBoundingClientRect().height < 44)
      .map(e => e.outerHTML.slice(0, 60))""")
    assert not small, small
    shot(page, "1-first-visit")
    print("ok  the front page asks for no names, and every control is at least 44 points")

    page.set_input_files("input[name=file]", files=[
        {"name": "Highway Star.mp3", "mimeType": "audio/mpeg", "buffer": b"x"}])
    page.wait_for_url("**/p/highway-star/1")
    assert (root / "highway-star" / "1" / "upload.mp3").read_bytes() == b"x"
    print("ok  picking a file starts at once, named after the file")


def invite_link(browser):
    context = browser.new_context(**PHONE)
    page = context.new_page()
    page.goto(f"{app}/#invite={INVITE}")
    assert note(page).startswith("Invite accepted: this browser remembers you for a year. "
                                  "Your invite: 5 of 5 songs left"), note(page)
    assert page.url == app + "/", page.url
    assert any(c["name"] == gate.COOKIE for c in context.cookies())
    shot(page, "6-invite-link")
    print("ok  an invite link unlocks this browser and leaves the address")
    page.goto(app + "/#invite=wrong-password-here")  # the server takes a second to refuse
    page.wait_for_function("document.querySelector('form.create .allowance')"
                           ".textContent.startsWith('This invite link did not work')")
    assert page.url == app + "/", page.url
    print("ok  a wrong invite link says so")


def used_up(browser):
    page = browser.new_context(**PHONE).new_page()
    page.goto(app + "/")
    for name in ("b", "c"):  # the third and last shared song of the day
        assert page.evaluate(f"""fetch('/api/upload?filename={name}.mp3',
          {{method: 'PUT', body: 'x'}}).then(r => r.status)""") == 200
    page.reload()
    assert note(page).startswith("Today's free songs are used up"), note(page)
    assert page.is_visible("input[name=password]")
    shot(page, "6-used-up")
    page.fill("input[name=url]", "https://example.org/song.mp3")
    page.get_by_role("button", name="Make drumless track").click()
    page.wait_for_function("document.querySelector('form.create .allowance').textContent"
                           ".includes('used up')")
    assert page.url == app + "/", page.url
    print("ok  when the shared songs are used up, the page says so and asks for a password")


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for check in (front_page, invite_link, used_up):
        check(browser)
    browser.close()
print("all phone-flow checks passed")
