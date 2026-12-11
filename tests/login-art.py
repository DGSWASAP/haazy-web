"""Check actual responsive asset requests on a loopback preview build."""

import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

HOST = "127.0.0.1:" + os.getenv("HAAZY_PREVIEW_PORT", "4173")
BASE = "http://" + HOST
ART = ("/brand/blue-heart", "/brand/green-flower")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    for width, height, dpr, suffix in [
        (320, 568, 1, "-220"),
        (390, 844, 1, "-220"),
        (390, 844, 2, "-440"),
        (390, 844, 3, ""),
        (1440, 960, 1, ""),
        (1440, 960, 2, ""),
    ]:
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=dpr, service_workers="block")
        context.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).netloc == HOST else r.abort())
        page = context.new_page()
        transferred = {}

        def record(response):
            path = urlsplit(response.url).path
            if path.startswith(ART):
                transferred[path] = len(response.body())

        page.on("response", record)
        page.goto(BASE + "/login")
        expect(page.get_by_label("학교 이메일")).to_be_editable()
        images = page.locator(".authheart, .authflower")
        assert images.evaluate_all(
            "imgs => imgs.every(img => img.complete && img.naturalWidth > 0 && img.clientWidth > 0)"
        )
        assert set(transferred) == {asset + suffix + ".webp" for asset in ART}, transferred
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        if suffix:
            assert sum(transferred.values()) < 199016
        print(f"PASS {width}px @ {dpr}x {sum(transferred.values())} art bytes", flush=True)
        context.close()
    browser.close()
