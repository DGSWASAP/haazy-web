"""An older room snapshot must not restore a deleted photo or move the read cursor back."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, ROOT, button, login, run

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
             "senderId": DEMO[PROFILE]["json"]["id"], "photo": {"url": path}}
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
    button(page, "사진 삭제").press("Enter")
    expect(page.get_by_text("다음 메시지", exact=True)).to_be_visible()
    expect(page.locator(".bubble")).to_have_text(["삭제된 사진", "다음 메시지"])
    expect(button(page, "사진 삭제")).to_have_count(0)
    expect(page.locator(".bubble img")).to_have_count(0)
    assert reads == [1]
    # A full snapshot is still authoritative about which messages are in the room.
    rows.pop(0)
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text(["다음 메시지"])


run(order, deleted_photo)
