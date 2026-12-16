"""Keyboard navigation in the loaded conversation. All messages are synthetic."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
START = 9007199254740993
PREVIOUS = "이전 검색 결과"
NEXT = "다음 검색 결과"


def message(i, text=None):
    return {"id": START + i, "chatRoomId": 5, "senderId": 42, "senderNickname": "친구",
            "content": text or f"대화 {i}", "createdAt": "2027-01-01T01:00:00Z"}


def enter(page, handlers, rows):
    reads, queries = [], []

    def mark(route):
        reads.append(route.request.post_data_json["lastReadMessageId"])
        route.fulfill(status=204)

    def history(route):
        queries.append(route.request.url)
        route.fulfill(json=rows)

    handlers["GET", ROOM] = lambda r: r.fulfill(json={
        **DEMO[ROOM]["json"], "lastReadMessageId": rows[-1]["id"],
    })
    handlers["GET", MESSAGES] = history
    handlers["PUT", ROOM + "/read"] = mark
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    return field(page, "대화 내용 검색"), reads, queries


def current(page, index):
    bubble = page.locator('.bubble[aria-current="true"]')
    expect(bubble).to_have_id(f"message-{START + index}")
    expect(bubble).to_be_in_viewport()


def moves(page, handlers):
    query, reads, requests = enter(page, handlers, [message(i) for i in range(36)])
    draft = field(page, "메시지")
    draft.fill("계속 작성할 내용")
    query.fill("대화")
    older, newer = button(page, PREVIOUS), button(page, NEXT)
    expect(newer).to_be_disabled()
    expect(page.locator(".chat-matches")).to_contain_text("36개")
    query.press("Enter")
    current(page, 35)
    expect(query).to_be_focused()
    older.press("Enter")
    current(page, 34)
    newer.click()
    current(page, 35)
    expect(newer).to_be_focused()
    expect(newer).to_be_disabled()
    query.fill("대화 1")
    expect(page.locator(".bubble[aria-current]")).to_have_count(0)
    for i in [19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 1]:
        query.press("Enter")
        current(page, i)
    expect(older).to_be_disabled()
    expect(page.locator(".chat-matches")).to_contain_text("11/11")
    query.press("Enter")
    current(page, 19)
    query.fill("")
    expect(page.locator(".chat-matches")).to_have_count(0)
    expect(page.locator(".bubble[aria-current]")).to_have_count(0)
    expect(draft).to_have_value("계속 작성할 내용")
    # Initial snapshot and the automatic reconnect check on STOMP ready.
    assert not reads and requests == [BASE + MESSAGES] * 2, (reads, requests)


def ime_and_links(page, handlers):
    rows = [message(0, "Haazy 소식\nhaazyrn:///features/home/Home?postId=6"),
            message(1, "공유한 대화")]
    query, reads, _ = enter(page, handlers, rows)
    query.fill("postId")
    expect(button(page, PREVIOUS)).to_be_disabled()
    expect(button(page, NEXT)).to_be_disabled()
    expect(page.locator(".chat-matches")).to_contain_text("0개")
    query.fill(" HaAzY ")
    query.dispatch_event("compositionstart")
    query.press("Enter")
    expect(page.locator(".bubble[aria-current]")).to_have_count(0)
    query.dispatch_event("compositionend")
    query.dispatch_event("keydown", {"key": "Enter", "isComposing": True})
    expect(page.locator(".bubble[aria-current]")).to_have_count(0)
    query.press("Enter")
    current(page, 0)
    expect(page.locator(".bubble a")).to_have_attribute("href", "/community/6")
    expect(button(page, PREVIOUS)).to_be_disabled()
    expect(button(page, NEXT)).to_be_disabled()
    assert not reads


def refresh(page, handlers):
    rows = [message(i) for i in range(30)]
    query, reads, _ = enter(page, handlers, rows)
    query.fill("대화 1")
    button(page, PREVIOUS).click()
    button(page, PREVIOUS).click()
    current(page, 18)
    rows.append(message(30, "대화 100"))
    rows.append(message(31, "필터 밖의 최신 글"))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".chat-matches")).to_contain_text("3/12")
    current(page, 18)
    assert not reads
    rows.pop(18)
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".chat-matches")).to_contain_text("11개")
    expect(page.locator(".bubble[aria-current]")).to_have_count(0)
    button(page, PREVIOUS).click()
    current(page, 30)
    assert not reads
    with page.expect_request(BASE + ROOM + "/read"):
        button(page, "새 메시지 보기 ↓").press("Enter")
    expect(query).to_have_value("")
    expect(page.locator(".chat-matches")).to_have_count(0)
    expect(page.locator(".bubble").last).to_be_in_viewport()
    assert reads == [START + 31]


def narrow(page, handlers):
    page.set_viewport_size({"width": 320, "height": 303})
    rows = [message(i) for i in range(105)]
    query, reads, _ = enter(page, handlers, rows)
    query.fill("대화")
    rows.append(message(105, "새 소식"))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    jump = button(page, "새 메시지 보기 ↓")
    expect(jump).to_be_visible()
    query.press("Enter")
    current(page, 104)
    for _ in range(99):
        page.keyboard.press("Enter")
    current(page, 5)
    expect(page.locator(".chat-matches")).to_contain_text("100/105")
    for control in (query, jump, button(page, PREVIOUS), button(page, NEXT), button(page, "메시지 보내기")):
        expect(control).to_be_in_viewport(ratio=1)
    assert query.bounding_box()["width"] >= 48
    assert not reads


run(moves, ime_and_links, refresh, narrow)
