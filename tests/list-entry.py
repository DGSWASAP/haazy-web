"""Real links, keyboard activation, and handoff of the pending home list."""
import re
import secrets
from collections import Counter

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, field, login, run

ERRANDS = "/api/errands?page=0&size=12"
LOST = "/lost/items?page=0&size=100"
BOARD = re.compile(r"/assets/boardList-[^/]+\.js$")
EXPLORE = re.compile(r"/assets/explore-[^/]+\.js$")


def link_to(page, path):
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    return page.locator(f'.sidebar a[href="{path}"]').first


def open_home(page):
    login(page, "/login")
    expect(page.locator(".showcase .offer").first).to_be_visible()


def overlap(page, path, chunk):
    delayed, reads = [], Counter()
    page.on("request", lambda r: reads.update([r.url.removeprefix(BASE)]))
    page.route(chunk, lambda r: delayed.append(r))
    open_home(page)
    link = link_to(page, path)
    link.hover()
    link.focus()
    assert reads[ERRANDS] == 0 and not delayed
    with page.expect_response(BASE + ERRANDS), page.expect_request(chunk):
        page.keyboard.press("Enter")
    expect(page.locator(".boardtiles")).to_have_count(0)
    delayed[0].fallback()
    expect(page.locator(".boardtiles .offer").first).to_be_visible()
    assert reads[ERRANDS] == 1


def errands(page, handlers):
    overlap(page, "/errands", BOARD)


def explore(page, handlers):
    overlap(page, "/explore", EXPLORE)


def handoff(page, handlers, path, warm=False):
    pending = []
    handlers["GET", "/lost/items"] = lambda route: pending.append(route)
    if warm:
        login(page, "/community")
        expect(page.locator(".communitylist .postrow").first).to_be_visible()
        with page.expect_request(BASE + LOST):
            link_to(page, "/").click()
        expect(page.locator(".showcase .offer").first).to_be_visible()
    else:
        with page.expect_request(BASE + LOST):
            open_home(page)
    link_to(page, path).click()
    expect(page.locator("main h1")).to_be_visible()
    expect(page).to_have_url(BASE + path)
    assert len(pending) == 1 and pending[0].request.failure is None
    pending[0].fulfill(json=DEMO[LOST]["json"])
    expect(page.locator('.boardtiles a[href="/lost/3"]')).to_be_visible()
    assert len(pending) == 1


def home_to_lost(page, handlers):
    handoff(page, handlers, "/lost")


def home_to_explore(page, handlers):
    handoff(page, handlers, "/explore")


def loaded_list(page, handlers):
    handoff(page, handlers, "/lost", warm=True)


def unrelated(page, handlers):
    pending = []
    handlers["GET", "/lost/items"] = lambda route: pending.append(route)
    with page.expect_request(BASE + LOST):
        open_home(page)
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + LOST):
        link_to(page, "/community").click()
    pending[0].abort()
    expect(page.locator(".communitylist .postrow").first).to_be_visible()


def cancel_before_mount(page, handlers):
    pending, chunks = [], []
    open_home(page)
    page.route(BOARD, lambda r: chunks.append(r))
    handlers["GET", "/api/errands"] = lambda r: pending.append(r)
    with page.expect_request(BASE + ERRANDS), page.expect_request(BOARD):
        link_to(page, "/errands").click()
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + ERRANDS):
        page.go_back()
    pending[0].abort()
    chunks[0].fallback()
    expect(page.locator(".showcase .offer").first).to_be_visible()


def switch_during_load(page, handlers):
    # A prepared response can arrive before the list code. Keep the import
    # pending across a same-tab logout and login, without reloading the page.
    chunks, reads = [], []
    data = DEMO[ERRANDS]["json"]

    def listing(route):
        title = "새 계정의 목록" if reads else "이전 계정의 목록"
        reads.append(title)
        route.fulfill(json={**data, "content": [{**data["content"][0], "title": title}]})

    page.route(BOARD, lambda route: chunks.append(route))
    page.route(BASE + ERRANDS, listing)
    handlers["POST", "/auth/user/logout/current"] = lambda route: route.fulfill(status=204)
    open_home(page)
    with page.expect_response(BASE + ERRANDS), page.expect_request(BOARD):
        link_to(page, "/errands").press("Enter")
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    button(page, "로그아웃").click()
    handlers["GET", PROFILE] = lambda route: route.fulfill(
        json={**DEMO[PROFILE]["json"], "id": 931, "grade": "BRONZE"},
    )
    field(page, "학교 이메일").fill("second@example.invalid")
    field(page, "비밀번호").fill(secrets.token_hex(12))
    button(page, "로그인").click()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    with page.expect_response(BASE + ERRANDS):
        link_to(page, "/errands").press("Enter")
    assert len(chunks) == 1
    chunks[0].fallback()
    expect(page.locator(".boardtiles .offer").first).to_contain_text("새 계정의 목록")
    expect(page.get_by_text("이전 계정의 목록", exact=True)).to_have_count(0)
    assert reads == ["이전 계정의 목록", "새 계정의 목록"]


def missing_code(page, handlers):
    pending, chunks = [], []
    open_home(page)
    page.route(EXPLORE, lambda r: chunks.append(r))
    handlers["GET", "/api/errands"] = lambda r: pending.append(r)
    with page.expect_request(BASE + ERRANDS), page.expect_request(EXPLORE):
        link_to(page, "/explore").click()
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + ERRANDS):
        chunks[0].fulfill(status=404, body="missing")
    pending[0].abort()
    expect(page.locator("main [role=alert]")).to_contain_text("화면을 불러오지 못했습니다.")


run(errands, explore, home_to_lost, home_to_explore, loaded_list, unrelated, cancel_before_mount,
    switch_during_load, missing_code)
