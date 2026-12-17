"""An older room snapshot must not restore a deleted photo or move the read cursor back."""
import time
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
BIG = 9007199254740993
PHOTO = next((ROOT / "demo/media").glob("*.jpg"))


def order(page, handlers):
    rows = [
        {"chatRoomId": 5, "id": BIG, "content": "마지막"},
        {"chatRoomId": 5, "id": BIG - 1, "content": "가운데"},
        {"chatRoomId": 5, "id": BIG - 1, "content": "가운데"},
        {"chatRoomId": 5, "id": 11, "content": "처음"},
    ]
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "lastReadMessageId": 1})
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    with page.expect_request(BASE + ROOM + "/read") as receipt:
        login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_text(["처음", "가운데", "마지막"])
    assert receipt.value.post_data_json["lastReadMessageId"] == BIG


def deleted_photo(page, handlers):
    path = MESSAGES + "/31/photo"
    photo = {"chatRoomId": 5, "id": 31, "kind": "PHOTO", "revision": 0,
             "senderId": DEMO[PROFILE]["json"]["id"], "photoDeleteUntil": int(time.time() * 1000) + 1200000, "photo": {"url": path}}
    rows, reads = [photo], []

    def image(route):
        reads.append(1)
        route.fulfill(path=PHOTO, content_type="image/jpeg")

    def remove(route):
        # The write is acknowledged, but a following list still has the old revision.
        rows.append({"chatRoomId": 5, "id": 32, "content": "다음 메시지"})
        route.fulfill(json={**photo, "revision": 1, "photo": {"deletedAt": "2026-12-12T01:00:00Z"}})

    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["GET", path] = image
    handlers["DELETE", path] = remove
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    page.on("dialog", lambda d: d.accept())
    login(page, "/chats/5")
    expect(page.locator(".bubble img")).to_be_visible()
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    button(page, "메시지 메뉴").press("Enter")
    page.get_by_role("menuitem", name="사진 삭제").press("Enter")
    expect(page.get_by_text("다음 메시지", exact=True)).to_be_visible()
    expect(page.locator(".bubble")).to_have_text(["삭제된 사진", "다음 메시지"])
    page.locator(".bubble").first.click(button="right")
    expect(page.get_by_role("menuitem", name="답장하기")).to_be_visible()
    expect(page.get_by_role("menuitem", name="사진 삭제")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.locator(".bubble img")).to_have_count(0)
    assert reads == [1]
    # A full snapshot is still authoritative about which messages are in the room.
    rows.pop(0)
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text(["다음 메시지"])


def manual_retry(page, handlers):
    reads, pending = [], []

    def history(route):
        reads.append(1)
        route.fulfill(json=[{"id": len(reads), "chatRoomId": 5, "content": f"동기화 {len(reads)}"}])

    handlers["GET", MESSAGES] = history
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_text("동기화 2")
    draft = field(page, "메시지")
    draft.fill("초안 유지")
    handlers["GET", MESSAGES] = lambda r: r.fulfill(status=503, json={})
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    retry = button(page, "다시 확인")
    expect(retry).to_be_enabled()
    handlers["GET", MESSAGES] = pending.append
    with page.expect_request(BASE + MESSAGES):
        retry.press("Enter")
    retry.press("Enter")
    expect(retry).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(retry).to_be_enabled()
    assert not pending
    with page.expect_request(BASE + MESSAGES):
        retry.press("Enter")
    expect(retry).to_be_disabled()
    # A real update during the retry still requires a follow-up.
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    handlers["GET", MESSAGES] = history
    pending.pop().fulfill(json=[])
    expect(page.locator(".bubble")).to_have_text("동기화 3")
    expect(retry).to_have_count(0)
    expect(draft).to_have_value("초안 유지")
    assert not pending


def first_read(page, handlers):
    listing = "/api/chat/rooms/my/page"
    room = {**DEMO[ROOM]["json"], "lastReadMessageId": "0", "lastMessage": None}
    rooms = [{**room, "id": 5 + i, "lastReadMessageId": value}
             for i, value in enumerate(["0", 0, None])]
    rows, reads = [], []

    def mark(route):
        reads.append(route.request.post_data_json["lastReadMessageId"])
        route.fulfill(status=204)

    handlers["GET", listing] = lambda r: r.fulfill(json={
        **DEMO[listing + "?page=0&size=20"]["json"], "content": rooms, "totalElements": 3,
    })
    handlers["GET", ROOM] = lambda r: r.fulfill(json=room)
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = mark
    login(page, "/chats")
    expect(page.locator(".roomrow")).to_have_count(3)
    page.locator(".roomrow").first.click()
    expect(page.get_by_text("첫 메시지를 보내보세요.", exact=True)).to_be_visible()
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    assert not reads
    rows.append({"chatRoomId": 5, "id": BIG, "content": "첫 대화"})
    with page.expect_request(BASE + ROOM + "/read"):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text("첫 대화")
    assert reads == [BIG]


def typing_during_refresh(page, handlers):
    source = DEMO[MESSAGES]["json"]
    rows = [
        {**source[n % 2], "id": n + 101, "content": f"대화 {n + 1}"}
        for n in range(100)
    ]
    handlers["GET", MESSAGES] = lambda route: route.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda route: route.fulfill(status=204)
    login(page, "/chats/5")
    bubbles = page.locator(".bubble")
    expect(bubbles).to_have_count(100)
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    draft = field(page, "메시지")
    send = button(page, "메시지 보내기")
    draft.press("a")
    expect(send).to_be_enabled()
    draft.press("Backspace")
    expect(send).to_be_disabled()
    draft.fill("답장 작성 중")
    draft.press("ArrowLeft")
    rows[0] = {**rows[0], "content": "기록 변경", "revision": 1}
    rows.append({**source[1], "id": 201, "content": "새로 도착"})
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(bubbles.first).to_have_text("기록 변경")
    expect(bubbles.last).to_have_text("새로 도착")
    expect(bubbles.last).to_be_in_viewport()
    expect(draft).to_be_focused()
    expect(draft).to_have_value("답장 작성 중")
    assert draft.evaluate("el => el.selectionStart === el.value.length - 1")
    expect(send).to_be_enabled()


def same_history_visible_again(page, handlers):
    page.add_init_script("""Object.defineProperty(document, 'hidden', {
      configurable: true, get: () => !window.tabShown,
    })""")
    reads = []
    rows = [{**DEMO[MESSAGES]["json"][1], "id": 501, "content": "같은 이력"}]
    room = {**DEMO[ROOM]["json"], "lastReadMessageId": 1}
    handlers["GET", ROOM] = lambda route: route.fulfill(json=room)
    handlers["GET", MESSAGES] = lambda route: route.fulfill(json=rows)

    def mark(route):
        reads.append(route.request.post_data_json["lastReadMessageId"])
        route.fulfill(status=204)

    handlers["PUT", ROOM + "/read"] = mark
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_text("같은 이력")
    assert not reads
    with page.expect_response(BASE + ROOM + "/read"):
        page.evaluate("""() => {
            window.tabShown = true;
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
    assert reads == [501], reads

    # An unchanged revision does not guarantee the server returned the same text.
    rows[0] = {**rows[0], "content": "같은 ID, 바뀐 이력"}
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text("같은 ID, 바뀐 이력")
    rows.clear()
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_count(0)
    assert reads == [501], reads


def updated_metadata(page, handlers):
    path = MESSAGES + "/31/photo"
    rows = [{"chatRoomId": 5, "id": 31, "kind": "PHOTO", "revision": 0, "senderId": BIG,
             "senderNickname": "처음 이름", "photo": {"url": path, "width": 200, "height": 300}}]
    requests = []

    def photo(route):
        requests.append(1)
        route.fulfill(path=PHOTO, content_type="image/jpeg")

    handlers["GET", path] = photo
    handlers["GET", MESSAGES] = lambda route: route.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda route: route.fulfill(status=204)
    login(page, "/chats/5")
    img = page.locator(".bubble img[src]")
    expect(img).to_have_css("--photo-width", "200px")
    expect(page.locator(".msg small")).to_have_text("처음 이름")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")

    rows[0]["senderNickname"] = "바뀐 이름"
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".msg small")).to_have_text("바뀐 이름")
    rows[0]["photo"]["width"] = 300
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(img).to_have_css("--photo-width", "300px")
    assert requests == [1], requests


run(order, deleted_photo, manual_retry, first_read, typing_during_refresh, same_history_visible_again, updated_metadata)
