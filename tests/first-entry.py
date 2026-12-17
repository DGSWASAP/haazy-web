"""Run with a loopback demo/preview.py build. All account data is synthetic."""

import json
import os
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + os.getenv("HAAZY_PREVIEW_PORT", "4173")
DEMO = Path(__file__).resolve().parents[1] / "demo"
RECORDS = json.loads((DEMO / "responses.json").read_text())
BOARD = "/community/posts?page=0&size=12"
CHAT = "/api/chat/rooms/my/page?page=0&size=20"
BOARD_CHUNK = re.compile(r"/assets/boardList-[^/]+\.js$")
CHAT_CHUNK = re.compile(r"/assets/chat-[^/]+\.js$")


def context_for(browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(BASE + "/") else route.abort())
    return context


def login(page, name="demo", destination=".showcase .offer"):
    page.get_by_label("학교 이메일").fill(name + "@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    page.get_by_role("button", name="로그인", exact=True).click()
    expect(page.locator(destination).first).to_be_visible()


def menu(page, path):
    page.get_by_role("button", name="메뉴 열기").click()
    return page.locator(f'.sidebar a[href="{path}"]').first


def first_load_and_history(browser):
    context = context_for(browser)
    page = context.new_page()
    reads = Counter()
    page.on("request", lambda request: reads.update([request.url.removeprefix(BASE)]))
    first = RECORDS[BOARD]["json"][0]
    page.route(BASE + BOARD, lambda route: route.fulfill(
        json=[{**first, "id": 500 + n, "title": f"합성 첫 페이지 {n}", "imageUrls": []}
              for n in range(12)]))
    page.route(BASE + "/community/posts?page=1&size=12",
               lambda route: route.fulfill(json=[{**first, "title": "합성 두 번째 페이지"}]))
    page.goto(BASE + "/login")
    assert page.locator('meta[name="haazy-fixture"]').count() == 1
    login(page)

    delayed = []
    page.route(BOARD_CHUNK, lambda route: delayed.append(route))
    link = menu(page, "/community")
    link.hover()
    link.focus()
    assert reads[BOARD] == reads[CHAT] == 0
    with page.expect_request(BASE + BOARD), page.expect_request(BOARD_CHUNK):
        page.keyboard.press("Enter")
    expect(page.locator(".communitylist")).to_have_count(0)
    delayed.pop().continue_()
    page.unroute(BOARD_CHUNK)
    expect(page.locator(".communitylist a")).to_have_count(12)
    assert reads[BOARD] == 1
    page.get_by_role("button", name="다음", exact=True).click()
    row = page.get_by_role("heading", name="합성 두 번째 페이지")
    row.click()
    expect(page.locator(".gallery img").first).to_be_visible()
    page.go_back()
    expect(row).to_be_visible()
    assert reads["/community/posts?page=1&size=12"] == 1

    page.route(CHAT_CHUNK, lambda route: delayed.append(route))
    with page.expect_request(BASE + CHAT), page.expect_request(CHAT_CHUNK):
        menu(page, "/chats").click()
    expect(page.locator(".roomrow")).to_have_count(0)
    delayed.pop().continue_()
    page.unroute(CHAT_CHUNK)
    expect(page.locator(".roomrow").first).to_be_visible()
    assert reads[CHAT] == 1
    page.go_back()
    expect(row).to_be_visible()
    with page.expect_request(BASE + CHAT):
        page.go_forward()
    expect(page.locator(".roomrow").first).to_be_visible()
    assert reads[CHAT] == 2

    # A new document with a valid session must still load a direct URL normally.
    page.route(CHAT_CHUNK, lambda route: delayed.append(route))
    with page.expect_request(CHAT_CHUNK):
        page.reload(wait_until="domcontentloaded")
    expect(page.locator("#main").get_by_role("status")).to_have_text("불러오는 중…")
    assert reads[CHAT] == 2
    delayed.pop().continue_()
    page.unroute(CHAT_CHUNK)
    expect(page.locator(".roomrow").first).to_be_visible()
    assert reads[CHAT] == 3
    context.close()
    print("PASS keyboard/click overlap, no hover prefetch, history page restore, chat refresh and direct entry", flush=True)


def session_and_errors(browser):
    context = context_for(browser)
    page = context.new_page()
    calls = Counter()
    pending = []
    refresh = False

    def fixture(route):
        request = route.request
        if not request.url.startswith(BASE + "/"):
            return route.abort()
        key = request.url.removeprefix(BASE)
        if key == "/auth/user/login" and request.method == "POST":
            name = request.post_data_json["email"].split("@")[0]
            assert name in ("a", "b")
            return route.fulfill(json={"accessToken": "synthetic-" + name})
        if request.method != "GET":
            return route.abort()
        if request.resource_type != "fetch":
            return route.continue_()
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        calls[(token, key)] += 1
        if key == "/auth/user/google-config":
            return route.fulfill(json={"clientId": None})
        if key == BOARD:
            if token == "synthetic-a":
                pending.append(route)
                return
            assert token == "synthetic-b"
            if calls[(token, key)] == 1:
                return route.fulfill(status=403, json={"message": "합성 권한 거부"})
            return route.fulfill(json=[{**RECORDS[BOARD]["json"][0], "title": "합성 B 게시글"}])
        if key == CHAT and token == "synthetic-b":
            if calls[(token, key)] == 1:
                return route.fulfill(status=401, json={"message": "합성 세션 만료"})
            if refresh:
                body = RECORDS[CHAT]["json"]
                return route.fulfill(json={**body, "content": [{**body["content"][0], "name": "합성 갱신 대화"}]})
        record = RECORDS.get(key, {})
        if "media" in record:
            return route.fulfill(path=DEMO / "media" / record["media"], content_type=record["type"])
        return route.fulfill(json=record.get("json", {}))

    page.route("**/*", fixture)
    page.goto(BASE + "/login")
    login(page, "a")
    with page.expect_request(BASE + BOARD):
        menu(page, "/community").click()
    with page.expect_event("requestfailed", predicate=lambda request: request.url == BASE + BOARD):
        page.locator('.dock a[href="/"]').click()
    pending.pop().abort()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    with page.expect_request(BASE + BOARD):
        menu(page, "/community").click()
    page.get_by_role("button", name="메뉴 열기").click()
    with page.expect_event("requestfailed", predicate=lambda request: request.url == BASE + BOARD):
        page.get_by_role("button", name="로그아웃", exact=True).click()
    pending.pop().abort()
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    login(page, "b")
    menu(page, "/community").click()
    expect(page.locator("#main").get_by_role("alert")).to_contain_text("합성 권한 거부")
    page.locator("#main").get_by_role("button", name="다시 시도").click()
    expect(page.get_by_role("heading", name="합성 B 게시글")).to_be_visible()
    assert calls[("synthetic-a", BOARD)] == 2 and calls[("synthetic-b", BOARD)] == 2
    menu(page, "/chats").click()
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    login(page, "b", destination=".roomrow")
    refresh = True
    expect(page.get_by_text("합성 갱신 대화", exact=True)).to_be_visible(timeout=14500)
    assert calls[("synthetic-b", CHAT)] == 3
    context.close()
    print("PASS rapid departure/logout cancellation, synthetic account isolation, 401/403 and timed chat update", flush=True)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    first_load_and_history(browser)
    session_and_errors(browser)
    browser.close()
