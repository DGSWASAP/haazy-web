"""Run against the loopback demo/preview.py server after npm run build."""

import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

HOST = "127.0.0.1:" + os.getenv("HAAZY_PREVIEW_PORT", "4173")
BASE = "http://" + HOST
PROFILE = json.loads((Path(__file__).resolve().parents[1] / "demo/responses.json").read_text())[
    "/api/users/me"
]["json"]


def run(browser):
    context = browser.new_context(locale="ko-KR", viewport={"width": 1440, "height": 960}, service_workers="block")
    context.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).netloc == HOST else r.abort())
    page = context.new_page()
    scripts = []
    page.on("request", lambda req: scripts.append(urlsplit(req.url).path) if req.resource_type == "script" else None)
    page.goto(BASE + "/login")
    assert page.locator('meta[name="haazy-fixture"]').count() == 1
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    page.get_by_role("button", name="로그인", exact=True).click()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    assert not any(re.search(r"/(boardList|boards|explore|chat|admin|account)-", path) for path in scripts)

    board_chunk = re.compile(r"/assets/boardList-[^/]+\.js$")
    page.route(board_chunk, lambda route: route.fulfill(status=404, body="Old chunk missing"))
    page.locator('.sidebar a[href="/community"]').first.click()
    expect(page.locator("#main").get_by_role("alert")).to_contain_text("화면을 불러오지 못했습니다.")
    page.unroute(board_chunk)
    page.get_by_role("button", name="페이지 새로고침").click()
    page.wait_for_url(BASE + "/community")
    expect(page.locator(".communitylist .postrow").first).to_be_visible()
    page.locator(".communitylist .postrow").first.click()
    expect(page.locator(".gallery img").first).to_be_visible()
    page.go_back()
    expect(page.locator(".communitylist .postrow").first).to_be_visible()

    chat_chunk = re.compile(r"/assets/chat-[^/]+\.js$")
    pending = []
    page.route(chat_chunk, lambda route: pending.append(route))
    with page.expect_request(chat_chunk):
        page.locator('.sidebar a[href="/chats"]').first.click()
    expect(page.locator("#main").get_by_role("status")).to_have_text("불러오는 중…")
    pending[0].continue_()
    page.unroute(chat_chunk)
    expect(page.locator(".roomrow").first).to_be_visible()
    page.goto(BASE + "/chats")
    expect(page.locator(".roomrow").first).to_be_visible()
    page.reload()
    expect(page.locator(".roomrow").first).to_be_visible()

    page.goto(BASE + "/admin")
    expect(page.get_by_role("heading", name="관리자 권한이 필요합니다.")).to_be_visible()
    assert not any("/admin-" in path for path in scripts)
    page.route(BASE + "/api/users/me", lambda route: route.fulfill(json={**PROFILE, "grade": "ADMIN"}))
    page.reload()
    expect(page.get_by_role("heading", name="운영 관리", exact=True)).to_be_visible()
    assert any("/admin-" in path for path in scripts)
    context.close()
    print("PASS deferred routes, 404 chunk reload, back/direct/reload, admin guard", flush=True)

    context = browser.new_context(service_workers="block")
    context.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).netloc == HOST else r.abort())
    page = context.new_page()
    page.goto(BASE + "/guides")
    expect(page.get_by_role("heading", name="이용 안내")).to_be_visible()
    page.locator('a[href="/login"]').first.click()
    expect(page.get_by_label("학교 이메일")).to_be_editable()
    context.close()
    print("PASS public guides and return to login", flush=True)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    run(browser)
    browser.close()
