"""Playwright's own page.wait_for_function needs eval(), which the pages'
policy header refuses. This waits the same way without it."""

import time

from playwright.sync_api import Error


def until(page, script: str, timeout: float = 30000) -> None:
    end = time.monotonic() + timeout / 1000
    while time.monotonic() < end:
        try:
            if page.evaluate(script):
                return
        except Error as e:
            if "context was destroyed" not in str(e):  # by the next page: look there
                raise
        page.wait_for_timeout(50)
    raise AssertionError(f"never came true on {page.url}: {script}")
