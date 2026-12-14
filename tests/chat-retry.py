"""Exercise a lost chat acknowledgement using only synthetic room messages."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"


def send_again(page, handlers):
    sent, rows = [], []

    def post(route):
        body = route.request.post_data_json
        sent.append(body)
        existing = next((row for row in rows if row["requestId"] == body["requestId"]), None)
        if not existing:
            existing = {**body, "id": 50 + len(rows), "chatRoomId": 5, "senderId": DEMO[PROFILE]["json"]["id"]}
            rows.append(existing)
        if len(sent) in (1, 4):
            return route.abort()
        route.fulfill(json=existing)

    handlers["POST", MESSAGES] = post
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.get_by_text("첫 메시지를 보내보세요.")).to_be_visible()
    text = field(page, "메시지")
    for i, draft in enumerate(["  오늘 모임  ", "오늘 모임", "오늘 모임", "다음 일정", "다른 일정"], 1):
        text.fill(draft)
        with page.expect_request(lambda r: r.method == "POST" and r.url == BASE + MESSAGES):
            text.press("Enter")
        if i in (1, 4):
            expect(page.locator(".composer [role=alert]")).to_be_visible()
            expect(text).to_have_value(draft)
        else:
            expect(text).to_have_value("")
        if i == 2:
            assert sent[0] == sent[1]
            expect(page.locator(".bubble")).to_have_text(["오늘 모임"])
        if i == 3:
            assert sent[1]["requestId"] != sent[2]["requestId"]
            expect(page.locator(".bubble")).to_have_text(["오늘 모임", "오늘 모임"])
    assert sent[3]["requestId"] != sent[4]["requestId"]
    expect(page.locator(".bubble").last).to_have_text("다른 일정")


run(send_again)
