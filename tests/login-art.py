"""Check actual responsive asset requests on a loopback preview build."""

import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

HOST = "127.0.0.1:" + os.getenv("HAAZY_PREVIEW_PORT", "4173")
BASE = "http://" + HOST
ART = ("/brand/blue-heart", "/brand/green-flower")
FONT = "/brand/ArchivoBlack-Regular"


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    for width, height, dpr, suffix in [
        (320, 568, 1, "-220"),
        (390, 844, 1, "-220"),
        (390, 844, 2, "-440"),
        (390, 844, 3, ""),
        (700, 960, 1, "-220"),
        (701, 960, 1, "-440"),
        (768, 1024, 1.5, "-440"),
        (768, 1024, 2, ""),
        (1024, 768, 1, "-440"),
        (1024, 768, 1.25, ""),
        (1189, 900, 1, "-440"),
        (1190, 900, 1, ""),
        (1440, 960, 1, ""),
        (1440, 960, 2, ""),
    ]:
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=dpr, service_workers="block")
        context.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).netloc == HOST else r.abort())
        page = context.new_page()
        transferred = {}
        fonts = []

        def record(response):
            path = urlsplit(response.url).path
            if path.startswith(ART):
                transferred[path] = len(response.body())
            if path.startswith(FONT):
                fonts.append((path, len(response.body())))

        page.on("response", record)
        page.goto(BASE + "/login")
        expect(page.get_by_label("학교 이메일")).to_be_editable()
        assert page.evaluate("async () => (await document.fonts.load('38px Archivo')).length === 1")
        assert len(fonts) == 1 and fonts[0][0] == FONT + ".woff2", fonts
        assert 0 < fonts[0][1] < 32000
        images = page.locator(".authheart, .authflower")
        assert images.evaluate_all(
            "imgs => imgs.every(img => img.complete && img.naturalWidth > 0 && img.clientWidth > 0)"
        )
        assert set(transferred) == {asset + suffix + ".webp" for asset in ART}, transferred
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        if suffix:
            # A smaller file still covers every displayed pixel at this density.
            widths = images.evaluate_all("imgs => imgs.map(img => parseFloat(getComputedStyle(img).width))")
            assert all(w * dpr <= int(suffix[1:]) for w in widths), (widths, dpr, suffix)
            assert sum(transferred.values()) < 199016
        print(f"PASS {width}px @ {dpr}x {sum(transferred.values())} art bytes, {fonts[0][1]} font bytes", flush=True)
        context.close()
    context = browser.new_context(service_workers="block")
    context.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).netloc == HOST else r.abort())
    context.route("**/*.woff2", lambda r: r.abort())
    page = context.new_page()
    with page.expect_response(BASE + FONT + ".ttf") as fallback:
        page.goto(BASE + "/login")
    assert fallback.value.ok
    assert page.evaluate("async () => (await document.fonts.load('38px Archivo')).length === 1")
    print("PASS original TTF fallback on a failed WOFF2 request", flush=True)
    context.close()
    browser.close()
