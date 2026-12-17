"""Verify Seoul day boundaries through the room list and refreshed message history."""
from playwright.sync_api import expect

from isolated_web import DEMO, button, field, login, run

ROOM = "/api/chat/rooms/5"
LIST = "/api/chat/rooms/my/page"
DEC_31 = "2026년 12월 31일 목요일"
JAN_1 = "2027년 1월 1일 금요일"
JAN_2 = "2027년 1월 2일 토요일"


def message(number, stamp):
    return {"chatRoomId": 5, "id": number, "senderId": 42, "senderNickname": "친구",
            "content": f"대화 {number}", "createdAt": stamp}


def open_room(page, handlers, rows):
    room = {**DEMO[ROOM]["json"], "name": "독서 모임", "unreadCount": 0,
            "lastReadMessageId": rows[-1]["id"], "lastMessage": rows[-1]}
    handlers["GET", LIST] = lambda r: r.fulfill(json={
        **DEMO[LIST + "?page=0&size=20"]["json"], "content": [room], "totalElements": 1,
    })
    handlers["GET", ROOM] = lambda r: r.fulfill(json=room)
    handlers["GET", ROOM + "/messages"] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats")
    link = page.locator(".roomrow")
    expect(link).to_contain_text("1월 1일")
    link.click()
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_count(len(rows))


def midnight_and_search(page, handlers):
    rows = [
        message(1, "2026-12-31T14:59:59.999999Z"),
        message(2, "2026-12-31T15:00:00Z"),
        message(3, "2027-01-01T00:01:00.123456"),
        message(4, "2026-12-31T15:02:00Z"),
    ]
    open_room(page, handlers, rows)
    box = page.get_by_role("region", name="대화 내용")
    days = box.get_by_role("separator")
    expect(days).to_have_text([DEC_31, JAN_1])
    expect(box.locator('[role="separator"] + .msg .bubble')).to_have_text(["대화 1", "대화 2"])
    expect(days.first).to_have_accessible_name(DEC_31)
    expect(box.locator(".msgmeta")).to_contain_text([
        "오후 11:59", "오전 12:00", "오전 12:01", "오전 12:02",
    ])
    assert box.evaluate("e => e.scrollWidth <= e.clientWidth")
    assert days.first.evaluate("e => e.clientHeight <= Math.ceil(parseFloat(getComputedStyle(e).lineHeight))")
    query = field(page, "대화 내용 검색")
    query.fill("대화 3")
    expect(days).to_have_text([JAN_1])
    expect(box.locator(".bubble")).to_have_text("대화 3")
    query.fill("결과 없음")
    expect(days).to_have_count(0)
    query.fill("")
    expect(days).to_have_text([DEC_31, JAN_1])
    expect(query).to_be_focused()


def history_updates(page, handlers):
    rows = [message(i, f"2027-01-01T12:{i:02}:00+09:00") for i in range(10, 31)]
    open_room(page, handlers, rows)
    box = page.get_by_role("region", name="대화 내용")
    days = box.get_by_role("separator")
    expect(days).to_have_text([JAN_1])
    expect(box.locator(".bubble").last).to_be_in_viewport()
    box.press("Home")
    expect(box).to_have_js_property("scrollTop", 0)
    first = page.locator("#message-10")
    top = first.bounding_box()["y"]
    rows.insert(0, message(9, "2027-01-01T00:00:00"))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(box.locator('[role="separator"] + .msg .bubble')).to_have_text(["대화 9"])
    expect(box).to_be_focused()
    assert abs(first.bounding_box()["y"] - top) <= 1

    anchor = page.locator("#message-14")
    anchor.evaluate("e => e.scrollIntoView({block: 'center'})")
    report = page.locator('a[aria-describedby="message-14"]')
    report.focus()
    top = anchor.bounding_box()["y"]

    # An earlier day can arrive while a message action has keyboard focus.
    rows.insert(0, message(8, "2026-12-31T23:59:00"))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(days).to_have_text([DEC_31, JAN_1])
    expect(box.locator('[role="separator"] + .msg .bubble')).to_have_text(["대화 8", "대화 9"])
    expect(report).to_be_focused()
    assert abs(anchor.bounding_box()["y"] - top) <= 1
    notice = page.locator(".chatbox [aria-live=polite]")
    expect(notice).to_be_empty()
    jump = button(page, "새 메시지 보기 ↓")
    expect(jump).to_have_count(0)

    rows.append(message(31, "2027-01-01T15:00:00Z"))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(days).to_have_text([DEC_31, JAN_1, JAN_2])
    expect(notice).to_have_text("새 메시지 1개가 도착했어요.")
    expect(report).to_be_focused()
    jump.press("Enter")
    expect(box).to_be_focused()
    expect(box.locator(".bubble").last).to_be_in_viewport()
    expect(jump).to_have_count(0)


def corrected_timestamp(page, handlers):
    rows = [message(i, "2027-01-01T03:00:00Z") for i in range(1, 4)]
    open_room(page, handlers, rows)
    days = page.locator(".messages").get_by_role("separator")
    expect(days).to_have_text([JAN_1])
    rows[1]["createdAt"] = "2027-01-02T04:01:00Z"
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(days).to_have_text([JAN_1, JAN_2, JAN_1])
    expect(page.locator(".msgmeta").nth(1)).to_contain_text("오후 01:01")
    field(page, "대화 내용 검색").fill("대화 3")
    expect(days).to_have_text([JAN_1])
    field(page, "대화 내용 검색").fill("")
    expect(days).to_have_text([JAN_1, JAN_2, JAN_1])
    rows[1]["createdAt"] = None
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(days).to_have_text([JAN_1])
    expect(page.locator(".msgmeta").nth(1)).not_to_contain_text("오후 01:01")


def room_labels(page, handlers):
    page.clock.install()
    template = DEMO[LIST + "?page=0&size=20"]["json"]
    rows = [{**template["content"][0], "id": i, "name": f"활동 모임 {i}", "unreadCount": 0,
             "lastMessage": message(i, "2027-01-01T00:00:00")} for i in range(1, 21)]
    reads = []

    def listing(route):
        reads.append(1)
        route.fulfill(json={**template, "content": rows, "totalElements": len(rows)})

    def poll():
        page.clock.fast_forward(10001)
        page.clock.fast_forward(300)

    handlers["GET", LIST] = listing
    login(page, "/chats")
    rooms = page.locator(".roomrow")
    expect(rooms).to_have_count(20)
    field(page, "검색").fill("모임")
    expect(rooms).to_have_count(20)
    target = page.locator('.roomrow[href="/chats/1"]')
    other = page.locator('.roomrow[href="/chats/10"]')
    other.focus()
    expect(target).to_contain_text("1월 1일")
    rows[0]["lastMessage"]["createdAt"] = "2027-01-01T16:00:00Z"
    poll()
    expect(target).to_contain_text("1월 2일")
    expect(other).to_be_focused()
    rows[0]["lastMessage"]["content"] = "새 내용"
    poll()
    expect(target.locator(".rowbody small")).to_have_text("새 내용")
    rows[0]["unreadCount"] = 1
    poll()
    expect(target.get_by_role("img", name="새 메시지")).to_be_visible()
    expect(target).not_to_contain_text("1월 2일")
    rows[0].update(name="👨‍👩‍👧 동아리 모임", unreadCount=0)
    rows.append(rows.pop(0))
    poll()
    expect(rooms.last).to_have_attribute("href", "/chats/1")
    expect(target.locator(".roomavatar")).to_have_text("👨‍👩‍👧")
    expect(target).to_contain_text("1월 2일")
    expect(other).to_contain_text("1월 1일")
    assert len(reads) == 5


run(midnight_and_search, history_updates, corrected_timestamp, room_labels)
