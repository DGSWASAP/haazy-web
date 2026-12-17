"""Verify the last outgoing message read by all active peers using local REST and STOMP."""
import time
import json

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, field, login, run

ROOM = "/api/chat/rooms/5"
TOPIC = "/topic/chat.5.reads"
SELF = DEMO[PROFILE]["json"]["id"]
BIG = 9007199254740993


def snapshot(last, extra=()):
    return {
        **DEMO[ROOM]["json"], "lastReadMessageId": BIG + 10,
        "members": [
            {"id": SELF, "nickname": "나", "lastReadMessageId": 0},
            {"id": 102, "nickname": "친구", "lastReadMessageId": last},
            *extra,
        ],
    }


ROWS = [
    {"id": BIG - 2, "chatRoomId": 5, "senderId": SELF, "content": "첫 글"},
    {"id": BIG - 1, "chatRoomId": 5, "senderId": SELF, "content": "두 번째"},
    {"id": BIG, "chatRoomId": 5, "senderId": SELF, "content": "최근 내 글"},
    {"id": BIG + 1, "chatRoomId": 5, "senderId": 102, "content": "상대 글"},
]


def marker(page, text=None):
    read = page.locator(".msgmeta").get_by_text("읽음", exact=True)
    expect(read).to_have_count(1 if text else 0)
    if text:
        expect(page.locator(".msg.mine").filter(has=read).locator(".bubble")).to_have_text(text)


def open_room(page, handlers, room, rows=ROWS):
    handlers["GET", ROOM] = lambda r: r.fulfill(json=room)
    handlers["GET", ROOM + "/messages"] = lambda r: r.fulfill(json=rows)
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_count(len(rows))


def group_and_filter(page, handlers):
    room = snapshot(BIG + 1, [
        {"id": 103, "nickname": "모임", "lastReadMessageId": BIG - 1},
        {"id": 104, "available": False, "lastReadMessageId": 0},
    ])
    open_room(page, handlers, room)
    marker(page, "두 번째")
    # Searching must not move the marker to a different matching row.
    search = field(page, "대화 내용 검색")
    search.fill("첫 글")
    expect(page.locator(".bubble")).to_have_count(1)
    marker(page)
    search.fill("")
    marker(page, "두 번째")


def no_reader(page, handlers):
    room = snapshot(BIG)
    room["members"][1]["available"] = False
    open_room(page, handlers, room)
    marker(page)


def no_member_positions(page, handlers):
    room = snapshot(BIG, [{"id": 103, "nickname": "미확인"}])
    open_room(page, handlers, room)
    marker(page)


def photo(page, handlers):
    path = ROOM + f"/messages/{BIG}/photo"
    handlers["GET", path] = lambda r: r.fulfill(status=404, json={})
    row = {**ROWS[2], "kind": "PHOTO", "photoDeleteUntil": int(time.time() * 1000) + 1200000, "photo": {"url": path}}
    open_room(page, handlers, snapshot(BIG), [row])
    expect(page.get_by_text("읽음", exact=True)).to_be_visible()
    expect(page.get_by_text("사진 삭제", exact=True)).to_have_count(0)
    button(page, "메시지 메뉴").press("Enter")
    expect(page.get_by_role("menuitem", name="사진 삭제")).to_be_visible()
    page.keyboard.press("Escape")
    meta = page.locator(".msgmeta")
    assert meta.evaluate("el => el.getBoundingClientRect().right <= innerWidth && el.getBoundingClientRect().left >= 0")


def subscribe(page):
    sockets = []

    def opening(socket):
        def receive(frame):
            if frame.startswith(("CONNECT", "STOMP")):
                socket.send("CONNECTED\nversion:1.2\nheart-beat:0,0\n\n\0")
            elif frame.startswith("SUBSCRIBE"):
                values = dict(line.split(":", 1) for line in frame.split("\n") if ":" in line)
                if values["destination"] == TOPIC:
                    sockets.append((socket, values["id"]))
        socket.on_message(receive)

    def notify(reader=102, room=5, position=BIG):
        for socket, subscription in sockets:
            socket.send(f"MESSAGE\ndestination:{TOPIC}\nsubscription:{subscription}\nmessage-id:1\n\n"
                        + json.dumps({"chatRoomId": room, "readerId": reader, "lastReadMessageId": position}) + "\0")
        assert sockets
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => resolve()))")
        page.clock.fast_forward(320)

    page.route_web_socket("**/*", opening)
    page.clock.install()
    return notify


def confirmed_updates(page, handlers):
    notify = subscribe(page)
    open_room(page, handlers, snapshot(BIG - 2))
    marker(page, "첫 글")
    pending, history = [], []
    handlers["GET", ROOM] = pending.append

    def messages(route):
        history.append(1)
        route.fulfill(json=ROWS)

    handlers["GET", ROOM + "/messages"] = messages
    notify(SELF)
    notify(room=8)
    notify(position=BIG - 2)
    notify(position=-1)
    assert not pending
    with page.expect_request(BASE + ROOM):
        notify()
    draft = field(page, "메시지")
    draft.fill("보내지 않은 내용")
    for _ in range(4):
        notify()
    assert len(pending) == 1
    marker(page, "첫 글")
    with page.expect_request(BASE + ROOM):
        pending[0].fulfill(json=snapshot(BIG - 1))
    marker(page, "두 번째")
    pending[1].fulfill(json=snapshot(BIG))
    marker(page, "최근 내 글")
    notify()
    assert not history and len(pending) == 2
    expect(draft).to_have_value("보내지 않은 내용")
    expect(draft).to_be_focused()


def hidden_and_denied(page, handlers):
    notify = subscribe(page)
    open_room(page, handlers, snapshot(BIG - 2))
    marker(page, "첫 글")
    page.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true})")
    denied = []

    def deny(route):
        denied.append(True)
        route.fulfill(status=403, json={})

    handlers["GET", ROOM] = deny
    notify()
    assert not denied
    with page.expect_response(BASE + ROOM):
        page.evaluate("delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))")
        page.clock.fast_forward(320)
    assert denied == [True]
    expect(page.get_by_text("대화방을 찾을 수 없거나 참여 중인 대화방이 아니에요.")).to_be_visible()
    expect(page.locator(".bubble")).to_have_count(0)
    marker(page)
    expect(button(page, "메시지 보내기")).to_be_disabled()


def retry_after_temporary_error(page, handlers):
    notify = subscribe(page)
    open_room(page, handlers, snapshot(BIG - 2))
    marker(page, "첫 글")
    handlers["GET", ROOM] = lambda r: r.fulfill(status=503, json={})
    with page.expect_response(BASE + ROOM):
        notify()
    marker(page, "첫 글")
    handlers["GET", ROOM] = lambda r: r.fulfill(json=snapshot(BIG))
    with page.expect_response(BASE + ROOM):
        page.clock.fast_forward(10001)
        page.clock.fast_forward(320)
    marker(page, "최근 내 글")


def offline_poll(page, handlers):
    page.clock.install()
    # Disconnect after the STOMP handshake starts. Closing an unopened route
    # races the browser's WebSocket constructor in this test harness.
    def offline(ws):
        def fail(frame):
            if frame.startswith(("STOMP", "CONNECT")):
                ws.close(code=1000)
        ws.on_message(fail)

    page.route_web_socket("**/*", offline)
    handlers["GET", ROOM] = lambda r: r.fulfill(json=snapshot(BIG - 1))
    handlers["GET", ROOM + "/messages"] = lambda r: r.fulfill(json=ROWS)
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("주기 조회")
    marker(page, "두 번째")
    reads = []

    def complete(route):
        reads.append(1)
        route.fulfill(json=snapshot(BIG))

    handlers["GET", ROOM] = complete
    with page.expect_response(BASE + ROOM):
        page.clock.fast_forward(10001)
        page.clock.fast_forward(320)
    marker(page, "최근 내 글")
    with page.expect_response(BASE + ROOM + "/messages"):
        page.clock.fast_forward(10001)
        page.clock.fast_forward(320)
    assert reads == [1]


run(group_and_filter, no_reader, no_member_positions, photo, confirmed_updates,
    hidden_and_denied, retry_after_temporary_error, offline_poll)
