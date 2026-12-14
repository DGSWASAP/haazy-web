"""Inbox selections and changing invitation states, using only local fixtures."""
from playwright.sync_api import expect

from isolated_web import BASE, button, login, run

INBOX = "/api/users/me/notifications"
INVITATION = "/api/chat/invitations/33"
STAMP = "2026-12-01T09:00:00Z"


def notice(number):
    return {"id": number, "source": "NOTICE", "type": "NOTICE", "targetId": number,
            "title": f"알림 {number}", "createdAt": STAMP}


def invitation():
    return {"id": 33, "source": "EVENT", "type": "CHAT_INVITATION", "targetId": 5,
            "title": "합성 초대", "invitationStatus": "PENDING", "createdAt": STAMP}


def open_inbox(page, handlers, items):
    pending = []
    handlers["GET", INBOX] = lambda r: r.fulfill(json={"content": items, "page": 0, "hasNext": False})
    handlers["GET", INVITATION] = lambda r: r.fulfill(json={"roomName": "합성 모임", "members": []})
    for item in items:
        handlers["PUT", f"{INBOX}/{item['source']}/{item['id']}/read"] = pending.append
        if item["type"] == "NOTICE":
            handlers["GET", f"/api/notices/{item['id']}"] = lambda r, item=item: r.fulfill(json={
                **item, "content": "공지 본문", "updatedAt": STAMP,
            })
    login(page, "/inbox")
    return page.locator(".inboxrow > .action > button"), pending


def latest_selection(page, handlers):
    rows, pending = open_inbox(page, handlers, [notice(31), notice(32)])
    with page.expect_request(BASE + INBOX + "/NOTICE/31/read"):
        rows.first.click()
    with page.expect_request(BASE + INBOX + "/NOTICE/32/read"):
        rows.last.click()
    pending[0].fulfill(status=204)
    expect(rows.first).to_contain_text("읽음")
    expect(page).to_have_url(BASE + "/inbox")
    pending[1].fulfill(status=204)
    expect(page).to_have_url(BASE + "/notices/32")
    expect(page.get_by_text("공지 본문")).to_be_visible()
    assert len(pending) == 2


def reselect_pending(page, handlers):
    rows, pending = open_inbox(page, handlers, [notice(31), notice(32)])
    with page.expect_request(BASE + INBOX + "/NOTICE/31/read"):
        rows.first.click()
    with page.expect_request(BASE + INBOX + "/NOTICE/32/read"):
        rows.last.click()
    rows.first.click()
    pending[1].fulfill(status=204)
    expect(rows.last).to_contain_text("읽음")
    pending[0].fulfill(status=204)
    expect(page).to_have_url(BASE + "/notices/31")
    assert len(pending) == 2


def dialog_wins(page, handlers):
    rows, pending = open_inbox(page, handlers, [notice(31), {**invitation(), "readAt": STAMP}])
    with page.expect_request(BASE + INBOX + "/NOTICE/31/read"):
        rows.first.click()
    rows.last.click()
    expect(button(page, "초대 수락")).to_be_visible()
    pending.pop().fulfill(status=503, json={})
    expect(rows.first).to_have_attribute("aria-busy", "false")
    expect(page.get_by_role("dialog")).to_be_visible()
    button(page, "닫기").click()
    expect(rows.first).to_contain_text("읽지 않음")
    with page.expect_request(BASE + INBOX + "/NOTICE/31/read"):
        rows.first.click()
    pending.pop().fulfill(status=503, json={})
    expect(page).to_have_url(BASE + "/notices/31")
    expect(page.locator(".chatnotice")).to_contain_text("읽음 표시")


def resolved_elsewhere(page, handlers):
    item = invitation()
    rows, pending = open_inbox(page, handlers, [item])
    with page.expect_request(BASE + INBOX + "/EVENT/33/read"):
        rows.first.click()
    expect(button(page, "초대 거절")).to_be_visible()
    page.keyboard.press("Escape")
    rows.first.press("Enter")
    expect(button(page, "초대 수락")).to_be_visible()
    assert len(pending) == 1
    item.update(invitationStatus="DECLINED", readAt=STAMP)
    pending.pop().fulfill(status=204)
    expect(rows.first).to_contain_text("거절함")
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(rows.first).to_be_focused()
    expect(rows.first).to_have_attribute("aria-disabled", "true")


def read_during_decision(page, handlers):
    item = invitation()
    decisions = []
    handlers["PUT", INVITATION + "/decision"] = decisions.append
    rows, pending = open_inbox(page, handlers, [item])
    with page.expect_request(BASE + INBOX + "/EVENT/33/read"):
        rows.first.click()
    with page.expect_request(BASE + INVITATION + "/decision"):
        button(page, "초대 수락").click()
    # The read receipt updates the row after the decision started.
    item.update({"readAt": STAMP, "title": "읽은 초대"})
    pending.pop().fulfill(status=204)
    expect(rows.first).to_contain_text("읽은 초대")
    valid = handlers["GET", INBOX]
    handlers["GET", INBOX] = lambda r: r.fulfill(status=503, json={})
    decisions.pop().fulfill(status=409, json={"code": "CHAT_INVITATION_CONFLICT"})
    retry = button(page, "다시 시도")
    expect(retry).to_be_visible()
    expect(rows.first).to_be_disabled()
    expect(rows.first).to_contain_text("상태 확인 필요")
    item["invitationStatus"] = "DECLINED"
    handlers["GET", INBOX] = valid
    retry.click()
    expect(rows.first).to_contain_text("거절함")
    expect(page.locator(".inboxrow [role=alert]")).to_have_count(0)


def lost_decision(page, handlers):
    item = {**invitation(), "readAt": STAMP}
    submitted = []

    def accept(route):
        submitted.append(route.request.post_data_json)
        item["invitationStatus"] = "ACCEPTED"
        route.fulfill(status=503, json={})

    handlers["PUT", INVITATION + "/decision"] = accept
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    rows, _ = open_inbox(page, handlers, [item])
    rows.first.click()
    button(page, "초대 수락").click()
    expect(rows.first).to_contain_text("수락함")
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.locator(".inboxrow [role=alert]")).to_have_count(0)
    expect(page).to_have_url(BASE + "/inbox")
    rows.first.press("Enter")
    expect(page).to_have_url(BASE + "/chats/5")
    assert submitted == [{"status": "ACCEPTED"}]


def confirmation_retry(page, handlers):
    item = {**invitation(), "readAt": STAMP}
    checks = []
    handlers["PUT", INVITATION + "/decision"] = lambda r: r.fulfill(status=503, json={})
    rows, _ = open_inbox(page, handlers, [item])
    rows.first.click()
    accept = button(page, "초대 수락")
    expect(accept).to_be_enabled()
    valid = handlers["GET", INBOX]
    handlers["GET", INBOX] = checks.append
    with page.expect_request(BASE + INBOX + "?*"):
        accept.click()
    expect(accept).to_be_disabled()
    expect(button(page, "초대 거절")).to_be_disabled()
    checks.pop().fulfill(status=503, json={})
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(rows.first).to_be_disabled()
    handlers["GET", INBOX] = valid
    button(page, "다시 시도").click()
    expect(rows.first).to_be_enabled()
    rows.first.click()
    expect(accept).to_be_enabled()
    page.keyboard.press("Escape")


run(latest_selection, reselect_pending, dialog_wins, resolved_elsewhere, read_during_decision,
    lost_decision, confirmation_retry)
