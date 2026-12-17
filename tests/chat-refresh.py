"""Explicit refresh shares work with the room list's event and polling reads."""
from urllib.parse import parse_qs, urlsplit

from isolated_web import BASE, DEMO, button, expect, field, login, run

ROOMS = "/api/chat/rooms/my/page"
LIST = DEMO[ROOMS + "?page=0&size=20"]["json"]
REFRESH = "대화방 목록 새로고침"


def listing(title, page=0, more=False):
    room = {**LIST["content"][0], "id": 5, "name": title}
    return {**LIST, "content": [room], "page": page, "hasNext": more,
            "totalElements": 21 if page or more else 1, "totalPages": 2 if page or more else 1}


def start(page, handlers):
    page.clock.install()
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=listing("미술 모임"))
    login(page, "/chats")
    row = page.locator(".roomrow strong")
    expect(row).to_have_text("미술 모임")
    pending = []
    handlers["GET", ROOMS] = pending.append
    return row, button(page, REFRESH), pending


def same_request(page, handlers):
    row, refresh, pending = start(page, handlers)
    field(page, "검색").fill("미술")
    # Start late in the interval so crossing its boundary does not also
    # expire the HTTP client's ten-second request timeout.
    page.clock.fast_forward(7000)
    with page.expect_request(BASE + ROOMS + "*"):
        refresh.press("Enter")
    expect(refresh).to_have_attribute("aria-busy", "true")
    refresh.press("Enter")
    page.clock.fast_forward(3100)
    page.clock.fast_forward(300)
    expect(row).to_have_text("미술 모임")
    pending[0].fulfill(json=listing("미술 자료실"))
    expect(row).to_have_text("미술 자료실")
    expect(refresh).to_be_focused()
    expect(refresh).to_be_enabled()
    expect(field(page, "검색")).to_have_value("미술")
    assert len(pending) == 1


def join_poll(page, handlers):
    row, refresh, pending = start(page, handlers)
    with page.expect_request(BASE + ROOMS + "*"):
        page.clock.fast_forward(10001)
        page.clock.fast_forward(300)
    refresh.press("Enter")
    expect(refresh).to_be_disabled()
    pending[0].fulfill(json=listing("새 모임"))
    expect(row).to_have_text("새 모임")
    expect(refresh).to_be_enabled()
    assert len(pending) == 1


def before_poll(page, handlers):
    row, refresh, pending = start(page, handlers)
    page.clock.fast_forward(10001)
    with page.expect_request(BASE + ROOMS + "*"):
        refresh.press("Enter")
    expect(refresh).to_be_disabled()
    pending[0].fulfill(json=listing("받은 목록"))
    expect(row).to_have_text("받은 목록")
    page.clock.fast_forward(300)
    assert len(pending) == 1
    # Taking over a scheduled poll must not prevent the following one.
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=listing("다음 목록"))
    with page.expect_request(BASE + ROOMS + "*"):
        page.clock.fast_forward(10001)
        page.clock.fast_forward(300)
    expect(row).to_have_text("다음 목록")
    assert len(pending) == 1


def later_page_and_retry(page, handlers):
    reads = []

    def load(route):
        number = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        reads.append(number)
        if len(reads) in (3, 5):
            return route.fulfill(status=503 if len(reads) == 3 else 403, json={})
        room = "모임 " + str(len(reads))
        route.fulfill(json=listing(room, number, not number))

    handlers["GET", ROOMS] = load
    login(page, "/chats")
    button(page, "다음").press("Enter")
    row = page.locator(".roomrow strong")
    expect(row).to_have_text("모임 2")
    field(page, "검색").fill("모임")
    refresh = button(page, REFRESH)
    refresh.click()
    expect(page.get_by_text("최신 목록을 불러오지 못했어요.")).to_be_visible()
    expect(row).to_have_text("모임 2")
    refresh.press("Enter")
    expect(row).to_have_text("모임 4")
    expect(field(page, "검색")).to_have_value("모임")
    expect(page.locator(".roomlist .pager span")).to_have_text("2페이지")
    refresh.press("Enter")
    expect(page.locator(".roomlist [role=alert]")).to_be_visible()
    expect(row).to_have_count(0)
    assert reads == [0, 1, 1, 1, 1]


def exit_or_compose(page, handlers):
    row, refresh, pending = start(page, handlers)
    if page.viewport_size["width"] >= 1000:
        handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
        page.locator(".roomrow").press("Enter")
        expect(page.locator(".bubble")).to_have_count(3)
        draft = field(page, "메시지")
        draft.fill("작성 중")
        with page.expect_request(BASE + ROOMS + "*"):
            refresh.press("Enter")
        expect(refresh).to_be_disabled()
        pending.pop().fulfill(json=listing("수정된 방"))
        expect(row).to_have_text("수정된 방")
        expect(draft).to_have_value("작성 중")
        expect(page.locator(".bubble")).to_have_count(3)
        return
    with page.expect_request(BASE + ROOMS + "*"):
        refresh.press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: ROOMS in req.url):
        page.get_by_role("link", name="대화 시작", exact=True).press("Enter")
    pending.pop().abort()
    expect(page).to_have_url(BASE + "/chats/new")


run(same_request, join_poll, before_poll, later_page_and_retry, exit_or_compose)
