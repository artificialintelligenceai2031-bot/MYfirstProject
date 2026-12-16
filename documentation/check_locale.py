"""Check English first launch in clean Chromium contexts against local Pibzu apps."""

import argparse
import re
from shutil import which

from playwright.sync_api import expect, sync_playwright

APPS = {
    "web": (3000, None),
    "creator": (3001, "Hello, creator!"),
    "admin": (3002, "Welcome back"),
}
LOCALES = ("en-US", "hi-IN", "gu-IN", "ar-SA", "ja-JP")


def check(page, app):
    port, heading = APPS[app]
    response = page.goto(f"http://localhost:{port}/", wait_until="domcontentloaded")
    if not response or not response.ok:
        raise RuntimeError(f"{app} did not respond successfully")
    expect(page.locator("html")).to_have_attribute("lang", re.compile(r"^en(-.*)?$"))
    if heading:
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        expect(page.get_by_role("button", name="Continue with Google", exact=True)).to_be_visible()
    else:
        for label in ("Home", "Explore", "Learn", "Saved", "Profile"):
            expect(page.get_by_text(label, exact=True).first).to_be_visible()
    page.evaluate("document.fonts.ready")
    overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    if overflow > 1:
        raise AssertionError(f"{app} page overflow of {overflow}px")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", action="append", choices=APPS)
    parser.add_argument("--chromium", default=which("chromium"))
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            for app in args.app or list(APPS):
                for locale in LOCALES:
                    for width in (390, 1280):
                        context = browser.new_context(
                            locale=locale, viewport={"width": width, "height": 844},
                            reduced_motion="reduce",
                        )
                        try:
                            page = context.new_page()
                            if page.evaluate("navigator.language") != locale:
                                raise AssertionError("Browser locale unavailable")
                            check(page, app)
                            print(f"PASS {app} {locale} {width}px", flush=True)
                        finally:
                            context.close()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
