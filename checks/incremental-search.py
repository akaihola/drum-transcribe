"""Check debounced search, stale replies, contained scrolling and explicit choice.

Run on atom with the project's Playwright environment. No cloud song is added.
"""

import tempfile
import threading
import time
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from drum_transcribe import ingest, serve

asked = []


def search(words: str) -> list[dict]:
    asked.append((words, time.monotonic()))
    if words == "Old":
        time.sleep(1.8)
    return [{"id": f"{i:011d}", "title": f"{words} song {i}", "channel": "Test", "duration": 240}
            for i in range(30)]


class Handler(serve.AppHandler):
    def do_GET(self):
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass  # an aborted old search is expected


search_mock = patch.object(ingest, "search_youtube", search)
search_mock.start()
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, root=Path(tempfile.mkdtemp())))
threading.Thread(target=server.serve_forever, daemon=True).start()

try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in (390, 1280):
            asked.clear()
            page = browser.new_page(viewport={"width": width, "height": 760})
            created = []
            page.route("**/api/create", lambda route, _request, created=created: (
                created.append(route.request.post_data_json),
                route.fulfill(status=400, content_type="application/json", body='{"error":"choice recorded"}')))
            page.route("https://i.ytimg.com/**", lambda route: route.fulfill(
                content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg"/>'))
            page.goto(f"http://localhost:{server.server_port}/")
            field = page.locator('form.create input[name="url"]')
            started = time.monotonic()
            field.fill("a")
            field.fill("ab")
            with page.expect_request("**/api/search?q=Old"):
                field.fill("Old")
            with page.expect_request("**/api/search?q=New"):
                field.fill("New")
            page.wait_for_selector('.hits button:has-text("New song 0")')
            page.wait_for_timeout(1200)  # the older reply must not replace newer results
            assert [q for q, _ in asked] == ["Old", "New"], asked
            assert asked[0][1] - started >= 0.9, "search did not wait for the typing pause"
            assert page.locator('.hits button').count() == 30
            assert "Old song" not in page.locator('.hits').inner_text()
            assert not created, "typing must not create a song"
            bounds = page.locator('.hits').evaluate("e=>({height:e.clientHeight,full:e.scrollHeight})")
            assert bounds["full"] > bounds["height"] and bounds["height"] <= 310, bounds
            scroll = page.evaluate("scrollY")
            page.locator('.hits').evaluate("e=>e.scrollTop=300")
            assert page.locator('.hits').evaluate("e=>e.scrollTop") > 0
            assert page.evaluate("scrollY") == scroll, "browsing results moved the whole page"
            field.fill("https://www.youtube.com/watch?v=00000000000")
            page.wait_for_timeout(1200)
            assert len(asked) == 2 and not created, "pasted links must wait for explicit submission"
            field.fill("Pick")
            page.wait_for_selector('.hits button:has-text("Pick song 0")')
            page.locator('.hits button').first.click()
            page.wait_for_selector('.pending:has-text("choice recorded")')
            assert len(created) == 1 and created[0]["url"].endswith("00000000000"), created
            print(f"ok {width}px: one-second debounce, newer reply, 30 scrollable choices, explicit creation", flush=True)
            page.close()
        browser.close()
finally:
    server.shutdown()
    search_mock.stop()

print("all incremental search checks passed")
