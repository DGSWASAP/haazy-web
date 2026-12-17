"""Report a specific synthetic chat message through the local web UI."""
from uuid import UUID

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
SAMPLE = DEMO[MESSAGES]["json"]
BIG = 9007199254740993


def enter(page, handlers, rows):
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(len(rows))


def submit(page, handlers):
    sent = []

    def receive(route):
        sent.append(route.request.post_data_json)
        if len(sent) == 1:
            return route.fulfill(status=503, json={"message": "접수 확인 필요"})
        route.fulfill(json={**sent[-1], "id": 52, "status": "PENDING"})

    handlers["POST", "/api/users/me/reports"] = receive
    enter(page, handlers, [SAMPLE[1], SAMPLE[2], {**SAMPLE[1], "id": BIG, "requestId": None}])
    row = page.locator(".msg").last
    trigger = button(row, "메시지 메뉴")
    item = page.get_by_role("menuitem", name="메시지 신고", exact=True)
    width = page.viewport_size["width"]
    if width == 320:
        trigger.tap()
    elif width == 390:
        trigger.press("Shift+F10")
        page.keyboard.press("End")
        expect(item).to_be_focused()
    else:
        row.locator(".bubble").click(button="right")
    expect(item).to_be_in_viewport(ratio=1)
    expect(item).to_have_accessible_description(SAMPLE[1]["content"])
    if width == 320:
        item.tap()
    elif width == 390:
        page.keyboard.press("Enter")
    else:
        item.click()
    expect(page).to_have_url(f"{BASE}/me/report?type=CHAT_MESSAGE&id={BIG}")
    expect(page.locator("main a.back")).to_have_attribute("href", "/chats/5")
    kind = page.get_by_role("combobox", name="대상 유형")
    expect(kind).to_have_value("CHAT_MESSAGE")
    expect(kind).to_be_disabled()
    expect(field(page, "대상 번호")).to_have_value(str(BIG))
    expect(field(page, "대상 번호")).not_to_be_editable()
    assert not sent
    reason = field(page, "신고 사유")
    reason.fill("  합성 신고 사유  ")
    button(page, "신고 접수").click()
    expect(page.get_by_role("alert")).to_have_text("접수 확인 필요")
    expect(reason).to_have_value("  합성 신고 사유  ")
    button(page, "신고 접수").click()
    expect(page).to_have_url(BASE + "/me/reports")
    assert len(sent) == 2 and sent[0] == sent[1]
    UUID(sent[0].pop("requestId"))
    assert sent[0] == {"targetType": "CHAT_MESSAGE", "targetId": BIG, "reason": "합성 신고 사유"}


def eligibility(page, handlers):
    removed = {"contentDeletedAt": "2026-12-10T09:22:00", "content": "삭제된 메시지", "revision": 1}
    enter(page, handlers, [SAMPLE[0], {**SAMPLE[1], **removed}, {**SAMPLE[2], **removed}])
    expect(page.locator(".mine a[href*='/me/report']")).to_have_count(0)
    page.locator(".mine .bubble").first.click(button="right")
    expect(page.get_by_role("menuitem", name="답장하기")).to_be_visible()
    expect(page.get_by_role("menuitem", name="메시지 신고")).to_have_count(0)
    page.keyboard.press("Escape")
    for row in page.locator(".msg").all()[1:]:
        expect(button(row, "메시지 메뉴")).to_have_count(0)
        expect(button(row, "답장하기")).to_have_count(0)
    peer = page.locator(".msg:not(.mine)")
    expect(peer.get_by_role("link", name="신고")).to_have_attribute("href", "/me/report?type=CHAT_MESSAGE&id=11")


def remaining_caption(page, handlers):
    rows = [{**SAMPLE[1], "kind": "PHOTO", "content": "남은 글", "revision": 1,
             "photo": {"deletedAt": "2026-12-10T09:22:00"}, "additionalPhotos": []}]
    enter(page, handlers, rows)
    button(page, "메시지 메뉴").press("Shift+F10")
    expect(page.get_by_role("menuitem")).to_have_text(["복사", "메시지 신고"])
    page.get_by_role("menuitem", name="메시지 신고").click()
    expect(page).to_have_url(BASE + "/me/report?type=CHAT_MESSAGE&id=11")
    page.locator("main a.back").click()
    expect(page.locator(".bubble")).to_contain_text("남은 글")
    expect(button(page, "답장하기")).to_have_count(0)


run(submit, eligibility, remaining_caption)
