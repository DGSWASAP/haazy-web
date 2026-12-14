"""Member actions must refer to a room we have not just left."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ROOM = "/api/chat/rooms/5"
INVITES = ROOM + "/invitations"
LEAVE = ROOM + "/participants/me"
PEOPLE = [{"id": 71, "nickname": "합성 가"}, {"id": 72, "nickname": "합성 나"}]


def members(page, handlers):
    page.on("dialog", lambda d: d.accept())
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "canInvite": True})
    handlers["GET", "/api/chat/rooms/candidates"] = lambda r: r.fulfill(json=PEOPLE)
    login(page, "/chats/5/members")
    field(page, "회원 이름").fill("합성")
    button(page, "회원 검색").press("Enter")
    actions = button(page, "초대 보내기")
    expect(actions).to_have_count(2)
    return actions, button(page, "채팅방 나가기")


def inviting(page, handlers):
    sent = []
    handlers["GET", INVITES] = lambda r: r.fulfill(json=[])
    handlers["POST", INVITES] = sent.append
    actions, leave = members(page, handlers)
    for index in [0, 1]:
        with page.expect_request(lambda r: r.method == "POST" and r.url == BASE + INVITES):
            actions.nth(index).click()
        expect(actions.nth(index)).to_be_disabled()
        expect(leave).to_be_disabled()
    assert [r.request.post_data_json["recipientId"] for r in sent] == [71, 72]
    handlers["GET", INVITES] = lambda r: r.fulfill(json=[PEOPLE[1]])
    sent[1].fulfill(json={"id": 10, "roomId": 5, "status": "PENDING"})
    expect(page.locator("#candidate-72")).to_contain_text("초대 대기")
    expect(leave).to_be_disabled()
    sent[0].fulfill(status=503, json={})
    expect(actions.first).to_be_enabled()
    expect(leave).to_be_enabled()
    expect(actions.last).to_be_disabled()


def leaving(page, handlers):
    left = []
    handlers["GET", INVITES] = lambda r: r.fulfill(json=[])
    handlers["DELETE", LEAVE] = left.append
    actions, leave = members(page, handlers)
    expect(actions.first).to_be_enabled()
    with page.expect_request(BASE + LEAVE):
        leave.click()
    expect(leave).to_be_disabled()
    expect(actions.first).to_be_disabled()
    expect(actions.last).to_be_disabled()
    left.pop().fulfill(status=503, json={})
    expect(leave).to_be_enabled()
    expect(actions.first).to_be_enabled()
    handlers["DELETE", LEAVE] = lambda r: r.fulfill(status=204)
    leave.click()
    expect(page).to_have_url(BASE + "/chats")


def pending_unavailable(page, handlers):
    handlers["GET", INVITES] = lambda r: r.fulfill(status=503, json={})
    actions, leave = members(page, handlers)
    retry = button(page, "다시 시도")
    expect(retry).to_be_visible()
    expect(actions.first).to_be_disabled()
    expect(leave).to_be_enabled()
    handlers["GET", INVITES] = lambda r: r.fulfill(json=[PEOPLE[0]])
    retry.click()
    expect(page.locator("#candidate-71")).to_contain_text("초대 대기")
    expect(actions.first).to_be_disabled()
    expect(actions.last).to_be_enabled()


run(inviting, leaving, pending_unavailable)
