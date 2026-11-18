"""Headless-Chromium screenshots of user-supplied URLs (and HTML rendering for logo cards)."""

from __future__ import annotations

from pathlib import Path

LICENCE = "Screenshot of user-supplied URL; creator is responsible for the right to show it"

# Common cookie/consent buttons; clicking one is best-effort.
_CONSENT = ["Accept all", "Accept", "I agree", "Agree", "Got it", "Allow all", "OK"]


def screenshot(url: str, out: Path, selector: str | None = None) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # Phone-width viewport at 2.5x: sites serve their mobile layout (large text), and the 394x346
        # aspect matches the top-half split card (~984x864), so nothing is cropped when it's shown there.
        page = browser.new_page(viewport={"width": 394, "height": 346}, device_scale_factor=2.5,
                                color_scheme="dark", is_mobile=True, has_touch=True)
        page.goto(url, wait_until="networkidle", timeout=45_000)
        for label in _CONSENT:
            btn = page.get_by_role("button", name=label, exact=True)
            if btn.count():
                try:
                    btn.first.click(timeout=1500)
                    page.wait_for_timeout(500)
                    break
                except Exception:  # noqa: BLE001 - consent banners vary wildly; never block on them
                    pass
        target = page.locator(selector).first if selector else page
        target.screenshot(path=str(out))
        browser.close()


def render_html(html: str, out: Path, *, selector: str, width: int, height: int, transparent: bool = False) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_content(html)
        page.locator(selector).screenshot(path=str(out), omit_background=transparent)
        browser.close()
