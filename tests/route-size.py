"""Measure built JS for real menu visits with local Vercel assets and fixture APIs."""
from gzip import compress
from urllib.parse import urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, STATIC, button, login, run


def watch_scripts(page):
    scripts = []

    def record(response):
        path = urlsplit(response.url).path
        if path.startswith("/assets/") and path.endswith(".js"):
            scripts.append((path, response.status))

    page.on("response", record)

    def report(visit):
        # These isolated responses use uncompressed files. Compress each script
        # separately for a comparable body size, including any repeated requests.
        assert scripts
        total = 0
        for path, status in scripts:
            asset = (STATIC / path.lstrip("/")).resolve()
            assert STATIC in asset.parents and status == 200, (path, status)
            total += len(compress(asset.read_bytes(), compresslevel=6, mtime=0))
        print(f"JS {page.viewport_size['width']}px {visit} {len(scripts)}개 {total:,} B (gzip 6)", flush=True)

    return report


def open_menu(page, path):
    if page.viewport_size["width"] <= 900:
        button(page, "메뉴 열기").click()
    page.locator(f'.sidebar a[href="{path}"]').first.press("Enter")
    expect(page).to_have_url(BASE + path)


def menu_visit(path, selector):
    def visit(page, handlers):
        report = watch_scripts(page)
        login(page, "/login")
        expect(page.locator(".showcase .offer").first).to_be_visible()
        if path == "/community":
            report("로그인 → 홈")
        open_menu(page, path)
        first = page.locator(selector).first
        expect(first).to_be_visible()
        report(f"홈 → {path}")
        if path == "/community":
            first.click()
            expect(page.locator("article.article")).to_be_visible()
            report("홈 → 커뮤니티 목록 → 글")

    visit.__name__ = "open_" + path.lstrip("/")
    return visit


def direct_post(page, handlers):
    report = watch_scripts(page)
    login(page, "/community/6")
    expect(page.locator("article.article")).to_be_visible()
    report("커뮤니티 글 직접 진입")


run(
    menu_visit("/community", '.communitylist a[href="/community/6"]'),
    menu_visit("/errands", ".boardtiles .offer"),
    menu_visit("/explore", ".boardtiles .offer"),
    menu_visit("/chats", ".roomrow"),
    menu_visit("/me", ".profilelayout .profilecard"),
    direct_post,
)
