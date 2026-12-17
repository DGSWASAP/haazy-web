"""Sender continuity and server-driven deletion deadlines in the built chat UI."""
from datetime import datetime, timezone
from playwright.sync_api import expect
from isolated_web import BASE, DEMO, PROFILE, ROOT, button, field, local_socket, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
SELF = DEMO[PROFILE]["json"]["id"]
PEER = "9007199254740992"
OTHER = "9007199254740993"
IMAGE = next((ROOT / "demo/media").glob("*.jpg"))


def row(number, stamp, sender=PEER, **extra):
    return {"id": number, "chatRoomId": 5, "senderId": sender, "senderNickname": "내이름" if sender == SELF else "하늘",
            "createdAt": stamp, "content": f"내용 {number}", **extra}


def menu(page, label):
    return page.get_by_role("menuitem", name=label, exact=True)


def enter(page, handlers, rows, **details):
    room = {**DEMO[ROOM]["json"], "lastReadMessageId": rows[-1]["id"], **details}
    handlers["GET", ROOM] = lambda r: r.fulfill(json=room)
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")


def continuity(page, handlers):
    stamp = "2026-12-17T09:06:01"
    rows = [
        row(1, "2026-12-17T09:00:00"), row(2, "2026-12-17T09:03:00"),
        row(3, "2026-12-17T09:06:00.000001"), row(4, stamp, OTHER),
        row(5, stamp, username="system"), row(6, stamp), row(7, stamp),
        row(8, stamp, SELF), row(9, stamp, SELF), row(10, "2026-12-17T09:17:00", SELF),
        row(11, "2026-12-17T14:59:59Z"), row(12, "2026-12-17T15:00:00Z"),
        row(13, None), row(14, "2026-12-18T00:00:01"),
    ]
    handlers["GET", f"/api/users/{PEER}/profile"] = lambda r: r.fulfill(json={
        "id": PEER, "nickname": "하늘", "avatarId": "star", "available": True, "grade": "BRONZE", "introduction": "테스트 프로필",
        "recruitingErrands": {"content": [], "page": 0, "size": 1, "totalElements": 0, "totalPages": 0, "hasNext": False},
    })
    enter(page, handlers, rows)
    expect(page.locator(".continued .bubble")).to_have_text(["내용 2", "내용 7", "내용 9"])
    expect(page.locator(".msg.mine > small, .continued > small, .continued .sender-button")).to_have_count(0)
    expect(page.locator(".messages")).not_to_contain_text("내이름")
    expect(page.locator(".msg.mine").first).to_have_accessible_name("내 메시지")
    group = page.locator(".msg").nth(1)
    expect(group).to_have_accessible_name("하늘님의 메시지")
    expect(group.locator(".msgmeta")).to_contain_text("오전 09:03")
    assert page.locator(".msg").evaluate_all("""rows => {
      const first = rows[0].querySelector(".bubble").getBoundingClientRect();
      const next = rows[1].querySelector(".bubble").getBoundingClientRect();
      return Math.abs(first.left - next.left) < 1 && next.top - rows[0].getBoundingClientRect().bottom <= 4;
    }""")
    trigger = button(group, "메시지 메뉴")
    if page.viewport_size["width"] < 700:
        trigger.tap()
    else:
        group.locator(".bubble").click(button="right")
    menu(page, "프로필 보기").press("Enter")
    expect(page.get_by_role("dialog")).to_contain_text("테스트 프로필")
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    trigger.press("Shift+F10")
    menu(page, "답장하기").press("Enter")
    expect(page.locator(".reply-preview")).to_contain_text("내용 2")
    field(page, "메시지").press("Escape")
    field(page, "대화 내용 검색").fill("내용 2")
    expect(page.locator(".msg .sender-button")).to_have_count(1)
    expect(page.locator(".continued")).to_have_count(0)


def open_until_deadline(page, handlers):
    # Freeze before opening the menu to exercise the exact inclusive millisecond.
    page.clock.install(time=datetime(2026, 12, 17, 1, 0, tzinfo=timezone.utc))
    end = int(datetime(2026, 12, 17, 1, 20, tzinfo=timezone.utc).timestamp() * 1000)
    path = MESSAGES + "/1/photo"
    rows = [row(1, "2026-12-17T10:00:00", SELF, kind="PHOTO", photo={"url": path}, additionalPhotos=[],
                textDeleteUntil=end, photoDeleteUntil=end)]
    handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    enter(page, handlers, rows)
    page.clock.pause_at(datetime(2026, 12, 17, 1, 1, tzinfo=timezone.utc))
    trigger = button(page, "메시지 메뉴")
    trigger.press("Shift+F10")
    expect(menu(page, "사진 삭제")).to_be_visible()
    page.clock.fast_forward(6 * 60 * 1000)
    expect(menu(page, "글 삭제")).to_be_visible()
    expect(menu(page, "사진 삭제")).to_be_visible()
    page.clock.fast_forward(13 * 60 * 1000)
    assert page.evaluate("Date.now()") == end
    expect(menu(page, "글 삭제")).to_be_visible()
    expect(menu(page, "사진 삭제")).to_be_visible()
    page.keyboard.press("End")
    expect(menu(page, "사진 삭제")).to_be_focused()
    page.clock.fast_forward(1)
    expect(menu(page, "글 삭제")).to_have_count(0)
    expect(menu(page, "사진 삭제")).to_have_count(0)
    expect(menu(page, "답장하기")).to_be_focused()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()


def clock_and_refresh(page, handlers):
    # A client clock far ahead of the server must not hide a valid action.
    now = 1700000000000
    rows = [row(1, "2023-11-15T07:13:20", SELF)]
    enter(page, handlers, rows, serverTimeMs=now)
    trigger = button(page, "메시지 메뉴")
    trigger.press("Shift+F10")
    expect(menu(page, "답장하기")).to_be_visible()
    expect(menu(page, "글 삭제")).to_have_count(0)
    rows[0]["textDeleteUntil"] = now + 1200000
    with page.expect_response(BASE + MESSAGES):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(menu(page, "글 삭제")).to_be_visible()
    rows[0].update(revision=1, content="삭제된 메시지", contentDeletedAt="2023-11-15T07:16:00", textDeleteUntil=None)
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text("삭제된 메시지")
    expect(page.get_by_role("menu")).to_have_count(0)
    trigger.press("Shift+F10")
    expect(menu(page, "글 삭제")).to_have_count(0)
    expect(menu(page, "복사")).to_have_count(0)


def previous_page(page, handlers):
    stamp = "2026-12-17T09:30:00"
    recent = [row(i, stamp) for i in range(10, 510)]
    enter(page, handlers, recent)
    expect(page.locator(".sender-button")).to_have_count(1)
    earlier = [row(7, stamp, OTHER), row(8, stamp, OTHER), row(9, stamp)]
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=earlier if "beforeId=" in r.request.url else recent)
    button(page, "이전 대화 보기").press("Enter")
    expect(page.locator(".bubble")).to_have_text(["내용 7", "내용 8", "내용 9"])
    expect(page.locator(".continued .bubble")).to_have_text("내용 8")
    expect(page.locator(".sender-button")).to_have_count(2)
    button(page, "최근 대화로 돌아가기").press("Enter")
    expect(page.locator(".bubble")).to_have_count(500)
    expect(page.locator(".msg").first.locator(".sender-button")).to_have_count(1)
    expect(page.locator(".continued")).to_have_count(499)


def expires_during_confirmation(page, handlers):
    end = page.evaluate("Date.now()") + 1200000
    path = MESSAGES + "/1/photo"
    handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    rows = [row(1, "2026-12-17T10:00:00", SELF, kind="PHOTO", photo={"url": path}, additionalPhotos=[],
                textDeleteUntil=end, photoDeleteUntil=end)]
    enter(page, handlers, rows)
    # The confirmation dialog can remain open while the server window expires.
    for name in ("글 삭제", "사진 삭제"):
        page.evaluate("""end => {
          Date.now = () => end - 5000;
          window.confirm = () => { Date.now = () => end + 1; return true; };
        }""", end)
        button(page, "메시지 메뉴").press("Shift+F10")
        menu(page, name).press("Enter")
        expect(page.locator(".msg [role=alert]")).to_contain_text("시간이 지났어요")
        expect(page.locator(".bubble")).to_contain_text("내용 1")
        expect(page.locator(".bubble img")).to_have_count(1)


def reconnect_after_deletion(page, handlers):
    sockets = []

    def connect(socket):
        sockets.append(socket)
        local_socket(socket)

    page.route_web_socket("**/*", connect)
    page.clock.install()
    now = page.evaluate("Date.now()")
    original = row(1, "2026-12-17T10:00:00", SELF, textDeleteUntil=now + 1200000, revision=0)
    rows = [original]
    enter(page, handlers, rows)
    button(page, "메시지 메뉴").press("Shift+F10")
    expect(menu(page, "글 삭제")).to_be_visible()
    for socket in sockets.copy():
        socket.close()
    expect(page.locator(".statuspill")).to_have_text("주기 조회")
    rows[0] = {**original, "content": "삭제된 메시지", "contentDeletedAt": "2026-12-17T10:01:00",
               "textDeleteUntil": None, "revision": 1}
    page.clock.fast_forward(2100)
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_text("삭제된 메시지")
    expect(page.get_by_role("menu")).to_have_count(0)
    # A delayed pre-delete history response must not undo the acknowledgement.
    rows[:] = [original, row(2, "2026-12-17T10:02:00")]
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text(["삭제된 메시지", "내용 2"])


run(continuity, open_until_deadline, clock_and_refresh, previous_page,
    expires_during_confirmation, reconnect_after_deletion)
