"""Keep room lists usable while membership and network latency change."""
import json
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


def updates_while_loading(page, handlers):
    page.clock.install()
    topic = "/topic/chat.5"
    sockets, pending = [], []

    def opening(socket):
        def receive(frame):
            if frame.startswith(("CONNECT", "STOMP")):
                socket.send("CONNECTED\nversion:1.2\nheart-beat:0,0\n\n\0")
            elif frame.startswith("SUBSCRIBE"):
                values = dict(line.split(":", 1) for line in frame.split("\n") if ":" in line)
                if values["destination"] == topic:
                    sockets.append((socket, values["id"]))
        socket.on_message(receive)

    def notify(number):
        socket, subscription = sockets[0]
        socket.send(f"MESSAGE\ndestination:{topic}\nsubscription:{subscription}\nmessage-id:{number}\n\n"
                    + json.dumps({"id": number, "chatRoomId": 5, "content": "합성 메시지"}) + "\0")

    def listing(name):
        return {**LIST, "totalElements": 1, "content": [{**LIST["content"][0], "id": 5, "name": name}]}

    page.route_web_socket("**/*", opening)
    handlers["GET", ROOMS] = lambda route: route.fulfill(json=listing("처음"))
    login(page, "/chats")
    row = page.locator(".roomrow strong")
    expect(row).to_have_text("처음")
    for _ in range(60):
        if sockets:
            break
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => resolve()))")
    assert sockets
    # The interval and realtime updates can fire together on a slow connection.
    handlers["GET", ROOMS] = pending.append
    with page.expect_request(BASE + ROOMS + "*"):
        poll(page)
    for i in range(8, 12):
        notify(i)
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => resolve()))")
        page.clock.fast_forward(320)
    with page.expect_request(BASE + ROOMS + "*", timeout=3000):
        pending[0].fulfill(json=listing("받은 응답"))
        expect(row).to_have_text("받은 응답")
        page.clock.fast_forward(300)
    assert len(pending) == 2
    pending[1].fulfill(json=listing("최신 목록"))
    expect(row).to_have_text("최신 목록")
    page.clock.fast_forward(300)
    assert len(pending) == 2


run(last_room_left, updates_while_loading)
