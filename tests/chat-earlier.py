"""Walk the web room's earlier pages with synthetic replies and lossless IDs."""
import time
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
START = 9007199254740993
ME = DEMO[PROFILE]["json"]["id"]
OLDER = BASE + MESSAGES + f"?limit=100&beforeId={START + 102}"


def message(n):
    return dict(id=START + n, chatRoomId=5, senderId=ME, content=f"합성 대화 {n}",
                createdAt="2026-12-01T08:30:00Z")


def start(page, handlers, load):
    recent = [message(i) for i in range(102, 602)]
    cursors, reads = [], []

    def history(route):
        query = parse_qs(urlsplit(route.request.url).query)
        if not query:
            return route.fulfill(json=recent[-500:])
        cursor = int(query["beforeId"][0])
        assert query == {"limit": ["100"], "beforeId": [str(cursor)]}
        cursors.append(cursor)
        load(route, cursor)

    def receipt(route):
        reads.append(route.request.post_data_json["lastReadMessageId"])
        route.fulfill(status=204)

    handlers["GET", ROOM] = lambda r: r.fulfill(json={
        **DEMO[ROOM]["json"], "lastReadMessageId": recent[-1]["id"],
    })
    handlers["GET", MESSAGES] = history
    handlers["PUT", ROOM + "/read"] = receipt
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_count(500)
    expect(page.locator(".bubble").last).to_be_in_viewport()
    assert not cursors and not reads
    return recent, cursors, reads


def previous(route, cursor):
    end = cursor - START
    route.fulfill(json=[message(i) for i in range(max(0, end - 100), end)])


def browse(page, handlers):
    recent, cursors, reads = start(page, handlers, previous)
    draft = field(page, "메시지")
    draft.fill("작성 중인 초안")
    query = field(page, "대화 내용 검색")
    button(page, "이전 대화 보기").press("Enter")
    rows = page.locator(".bubble")
    expect(rows).to_have_count(100)
    expect(rows.first).to_have_text("합성 대화 2")
    expect(rows.last).to_have_text("합성 대화 101")
    expect(page.locator(".messages")).to_be_focused()
    expect(button(page, "더 이전 대화")).to_be_in_viewport()
    original = page.locator(".history-controls").bounding_box()
    query.fill("합성 대화 101")
    expect(rows).to_have_count(1)
    query.fill("합성 대화 601")
    expect(rows).to_have_count(0)
    expect(page.get_by_text("검색 결과가 없어요.", exact=True)).to_be_visible()
    assert abs(page.locator(".history-controls").bounding_box()["y"] - original["y"]) < 2
    query.fill("")
    button(page, "더 이전 대화").press("Enter")
    expect(rows).to_have_text(["합성 대화 0", "합성 대화 1"])
    expect(button(page, "더 이전 대화")).to_have_count(0)
    button(page, "다음 대화").press("Enter")
    expect(rows).to_have_count(100)
    assert cursors == [START + 102, START + 2, START + 102]
    recent.append({**message(602), "senderId": 222})
    with page.expect_response(OLDER):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(button(page, "새 메시지 보기 ↓")).to_be_visible()
    expect(rows).to_have_count(100)
    assert not reads
    with page.expect_request(BASE + ROOM + "/read"):
        button(page, "최근 대화로 돌아가기").press("Enter")
    expect(rows).to_have_count(500)
    expect(rows.last).to_have_text("합성 대화 602")
    expect(rows.last).to_be_in_viewport()
    expect(draft).to_have_value("작성 중인 초안")
    assert reads == [START + 602]


def invalid_and_retry(page, handlers):
    replies = [503, [message(102)], [message(8), message(7)], [message(1), message(1)],
               [{**message(15), "chatRoomId": 7}], [message(i) for i in range(101)], []]

    def respond(route, cursor):
        value = replies.pop(0)
        if isinstance(value, int):
            return route.fulfill(status=value, json={})
        route.fulfill(json=value)

    start(page, handlers, respond)
    button(page, "이전 대화 보기").press("Enter")
    for _ in range(6):
        expect(page.locator(".history-controls [role=alert]")).to_be_visible()
        expect(page.locator(".bubble")).to_have_count(0)
        with page.expect_response(OLDER):
            button(page, "다시 시도").press("Enter")
    expect(page.get_by_text("더 이전 대화가 없어요.", exact=True)).to_be_visible()
    expect(page.get_by_text("첫 메시지를 보내보세요.", exact=True)).to_have_count(0)
    button(page, "최근 대화로 돌아가기").click()
    expect(page.locator(".bubble")).to_have_count(500)


def leave_during_load(page, handlers):
    pending = []
    start(page, handlers, lambda r, cursor: pending.append(r))
    with page.expect_request(OLDER):
        button(page, "이전 대화 보기").press("Enter")
    expect(page.get_by_text("이전 대화를 불러오는 중…", exact=True)).to_be_visible()
    with page.expect_event("requestfailed", predicate=lambda req: req.url == OLDER):
        button(page, "최근 대화로 돌아가기").press("Enter")
    pending.pop().abort()
    expect(page.locator(".bubble")).to_have_count(500)
    expect(page.locator(".bubble").last).to_be_in_viewport()


def denied(page, handlers):
    start(page, handlers, lambda r, cursor: r.fulfill(status=403, json={}))
    button(page, "이전 대화 보기").click()
    expect(page.locator(".chatnotice")).to_contain_text("참여 중인 대화방이 아니에요.")
    expect(field(page, "메시지")).to_be_disabled()
    expect(page.locator(".bubble")).to_have_count(0)
    expect(page.locator(".history-controls")).to_have_count(0)


def revoked_during_load(page, handlers):
    pending = []
    start(page, handlers, lambda r, cursor: pending.append(r))
    with page.expect_request(OLDER):
        button(page, "이전 대화 보기").press("Enter")
    handlers["GET", MESSAGES] = lambda r: r.fulfill(status=404, json={})
    with page.expect_event("requestfailed", predicate=lambda req: req.url == OLDER):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    pending.pop().abort()
    expect(page.locator(".chatnotice")).to_contain_text("참여 중인 대화방이 아니에요.")
    expect(page.locator(".bubble")).to_have_count(0)
    expect(page.locator(".history-controls")).to_have_count(0)
    expect(field(page, "메시지")).to_be_disabled()


def deleted_photo(page, handlers):
    path = MESSAGES + f"/{START + 3}/photo"
    photo = {**message(3), "kind": "PHOTO", "revision": 0, "photoDeleteUntil": int(time.time() * 1000) + 1200000, "photo": {"url": path}}
    handlers["GET", path] = lambda r: r.fulfill(
        path=next((ROOT / "demo/media").glob("*.jpg")), content_type="image/jpeg")
    handlers["DELETE", path] = lambda r: r.fulfill(json={
        **photo, "revision": 1, "photo": {"deletedAt": "2026-12-12T01:00:00Z"},
    })
    page.on("dialog", lambda d: d.accept())
    start(page, handlers, lambda r, cursor: r.fulfill(json=[photo]))
    button(page, "이전 대화 보기").press("Enter")
    expect(page.locator(".bubble img")).to_be_visible()
    # The historical snapshot still contains the old photo revision.
    button(page, "메시지 메뉴").press("Enter")
    with page.expect_response(OLDER):
        page.get_by_role("menuitem", name="사진 삭제").press("Enter")
    expect(page.locator(".bubble")).to_have_text("삭제된 사진")
    page.locator(".bubble").first.click(button="right")
    expect(page.get_by_role("menuitem", name="답장하기")).to_be_visible()
    expect(page.get_by_role("menuitem", name="사진 삭제")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.locator(".bubble img")).to_have_count(0)


def send_from_history(page, handlers):
    recent, _, _ = start(page, handlers, previous)

    def send(route):
        recent.append({**message(602), **route.request.post_data_json})
        route.fulfill(json=recent[-1])

    handlers["POST", MESSAGES] = send
    button(page, "이전 대화 보기").click()
    expect(page.locator(".bubble")).to_have_count(100)
    draft = field(page, "메시지")
    draft.fill("새 메시지")
    draft.press("Enter")
    expect(page.locator(".bubble").last).to_have_text("새 메시지")
    expect(page.locator(".bubble").last).to_be_in_viewport()
    expect(draft).to_have_value("")
    expect(draft).to_be_focused()


def short_room(page, handlers):
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(3)
    expect(button(page, "이전 대화 보기")).to_have_count(0)


run(browse, invalid_and_retry, leave_during_load, denied, revoked_during_load, deleted_photo,
    send_from_history, short_room)
