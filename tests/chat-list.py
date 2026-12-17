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


def return_from_shared_post(page, handlers):
    rooms = [{**LIST["content"][0], "id": i, "name": name}
             for i, name in [(5, "자료 모임"), (6, "수학 모임")]]
    handlers["GET", ROOMS] = lambda r: r.fulfill(json={**LIST, "totalElements": 2, "content": rooms})
    handlers["GET", "/api/chat/rooms/5/messages"] = lambda r: r.fulfill(json=[
        {"id": 1, "chatRoomId": 5, "content": "공유 글\nhaazyrn:///features/home/Home?postId=6"},
    ])
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats")
    search = field(page, "검색")
    search.fill("자료")
    page.locator(".roomrow").press("Enter")
    shared = page.locator(".bubble a")
    expect(shared).to_be_visible()
    shared.press("Enter")
    expect(page).to_have_url(BASE + "/community/6")
    page.go_back()
    expect(shared).to_be_visible()
    if page.viewport_size["width"] >= 1000:
        expect(search).to_have_value("자료")
        search.fill("수학")
        expect(page.locator(".roomrow strong")).to_have_text("수학 모임")
    page.go_back()
    expect(page).to_have_url(BASE + "/chats")
    expect(search).to_have_value("자료")
    expect(page.locator(".roomrow strong")).to_have_text("자료 모임")
    assert "자료" not in page.evaluate("JSON.stringify(history.state)")
    if page.viewport_size["width"] >= 1000:
        page.go_forward()
        expect(shared).to_be_visible()
        expect(search).to_have_value("수학")
        assert "수학" not in page.evaluate("JSON.stringify(history.state)")


def search_last_message(page, handlers):
    page.clock.install()
    latest = [
        {"content": "학교 앞 Cafe에서 만나요"},
        {"content": "발표 준비\nhaazyrn:///features/home/Home?postId=9007199254740993"},
        {"kind": "PHOTO", "content": "전송용 사진 정보"},
        None,
        {"kind": "PHOTO", "content": "단체 여행", "additionalPhotos": [],
         "photo": {"deletedAt": "2026-12-17T11:02:03"}},
        {"kind": "PHOTO", "content": "삭제된 메시지", "additionalPhotos": [],
         "contentDeletedAt": "2026-12-17T11:02:03"},
    ]
    requests = []

    def listing(route):
        requests.append(route.request.url)
        data = [{**LIST["content"][0], "id": i, "name": f"모임 {i}", "lastMessage": last}
                for i, last in enumerate(latest, start=1)]
        route.fulfill(json={**LIST, "content": data, "totalElements": len(data)})

    handlers["GET", ROOMS] = listing
    login(page, "/chats")
    names = page.locator(".roomrow strong")
    expect(names).to_have_count(len(latest))
    search = field(page, "검색")
    for term, number in [(" cAfE ", 1), ("발표", 2), ("커뮤니티", 2), ("사진", 3), ("모임 4", 4),
                         ("단체 여행", 5), ("삭제된 메시지", 6)]:
        search.fill(term)
        expect(names).to_have_text(f"모임 {number}")
    for term in ["haazyrn", "9007199254740993", "전송용", "대화를 시작해"]:
        search.fill(term)
        expect(names).to_have_count(0)
    search.fill("학교 앞")
    expect(names).to_have_text("모임 1")
    assert len(requests) == 1
    latest[0] = {"content": "약속을 바꿨어요"}
    latest[2] = {**latest[5], "photo": {"url": "/api/chat/rooms/3/messages/7/photo"}}
    with page.expect_request(BASE + ROOMS + "*"):
        poll(page)
    expect(names).to_have_count(0)
    expect(search).to_be_focused()
    expect(search).to_have_value("학교 앞")
    search.fill("사진")
    expect(names).to_have_text("모임 3")
    search.fill("삭제된 메시지")
    expect(names).to_have_text("모임 6")
    search.fill("")
    expect(names).to_have_count(len(latest))
    assert len(requests) == 2


run(last_room_left, updates_while_loading, return_from_shared_post, search_last_message)
