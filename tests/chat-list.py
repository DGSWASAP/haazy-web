"""Keep room lists usable while membership and network latency change."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ROOMS = "/api/chat/rooms/my/page"
LIST = DEMO[ROOMS + "?page=0&size=20"]["json"]


def poll(page):
    page.clock.fast_forward(10001)
    page.clock.fast_forward(300)


def last_room_left(page, handlers):
    page.clock.install()
    pages = []
    item = LIST["content"][0]
    first = [{**item, "id": i + 10, "name": f"공부 모임 {i}"} for i in range(20)]
    last = [{**item, "name": "공부 모임 마지막"}]

    def listing(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        pages.append(index)
        route.fulfill(json={**LIST, "content": last if index else first, "page": index,
                            "totalPages": 2 if last else 1, "totalElements": 20 + len(last),
                            "hasNext": bool(last) and not index})

    handlers["GET", ROOMS] = listing
    login(page, "/chats")
    button(page, "다음").press("Enter")
    expect(page.locator(".roomrow")).to_have_count(1)
    search = field(page, "검색")
    search.fill("공부 모임 2")
    expect(page.locator(".roomrow")).to_have_count(0)
    # Filtering this page should not in itself navigate to another page.
    expect(page.locator(".roomlist .pager span")).to_have_text("2페이지")
    last.clear()
    with page.expect_request(BASE + ROOMS + "*"):
        poll(page)
    expect(page.locator(".roomrow strong")).to_have_text("공부 모임 2")
    expect(search).to_be_focused()
    expect(search).to_have_value("공부 모임 2")
    expect(page.locator(".roomlist .pager")).to_have_count(0)
    assert pages == [0, 1, 1, 0]


run(last_room_left)
