"""Manual inbox refresh, paging, settings links and pending reads with local responses."""
from urllib.parse import parse_qs, urlsplit

from isolated_web import BASE, button, expect, login, run

INBOX = "/api/users/me/notifications"
FIRST = BASE + INBOX + "?page=0&size=20"


def items(n, number=0):
    return {"page": number, "hasNext": number == 0, "content": [
        {"id": n, "source": "NOTICE", "type": "NOTICE", "targetId": n,
         "title": f"알림 {n}", "createdAt": "2026-12-01T12:00:00Z"},
    ]}


def setup(page, handlers):
    calls = []

    def read(route):
        query = parse_qs(urlsplit(route.request.url).query)
        if query["size"] == ["1"]:
            return route.fulfill(json=items(31))
        assert query["size"] == ["20"]
        current = int(query["page"][0])
        calls.append(current)
        route.fulfill(json=items(31 - current, current))

    handlers["GET", INBOX] = read
    login(page, "/inbox")
    row = page.locator(".inboxrow [data-page-item]")
    expect(row).to_contain_text("알림 31")
    assert calls == [0]
    return row, calls


def refresh_keyboard(page, handlers):
    row, _ = setup(page, handlers)
    pending = []
    handlers["GET", INBOX] = pending.append
    refresh = button(page, "알림 새로고침")
    with page.expect_request(FIRST):
        refresh.press("Enter")
    expect(refresh).to_have_attribute("aria-busy", "true")
    expect(row).to_be_disabled()
    refresh.press("Enter")
    row.press("Enter")
    expect(row).to_contain_text("알림 31")
    refresh.focus()
    pending.pop().fulfill(json={**items(32), "newUntil": "2099-01-02T09:00:00Z"})
    expect(row).to_contain_text("알림 32")
    expect(page.locator("#notification-status")).to_contain_text("새 알림")
    expect(refresh).to_be_focused()
    expect(refresh).to_be_enabled()
    expect(row).to_be_enabled()
    assert not pending


def temporary_and_denied(page, handlers):
    row, _ = setup(page, handlers)
    handlers["GET", INBOX] = lambda r: r.fulfill(status=503, json={})
    button(page, "알림 새로고침").click()
    expect(page.get_by_text("최신 목록을 불러오지 못했어요.")).to_be_visible()
    expect(row).to_contain_text("알림 31")
    handlers["GET", INBOX] = lambda r: r.fulfill(json=items(32))
    button(page, "다시 시도").press("Enter")
    expect(row).to_contain_text("알림 32")
    handlers["GET", INBOX] = lambda r: r.fulfill(status=403, json={})
    button(page, "알림 새로고침").press("Enter")
    expect(row).to_have_count(0)
    expect(page.locator("main [role=alert]")).to_be_visible()


def latest_and_settings(page, handlers):
    row, calls = setup(page, handlers)
    button(page, "다음").press("Enter")
    expect(row).to_contain_text("알림 30")
    page.get_by_role("link", name="알림 설정", exact=True).press("Enter")
    expect(page).to_have_url(BASE + "/settings/notifications")
    expect(page.get_by_text("등록된 기기")).to_be_visible()
    page.get_by_role("link", name="알림함으로").press("Enter")
    expect(page).to_have_url(BASE + "/inbox")
    expect(row).to_contain_text("알림 30")
    button(page, "최신 알림 보기").press("Enter")
    expect(row).to_contain_text("알림 31")
    expect(button(page, "알림 새로고침")).to_be_focused()
    assert calls == [0, 1, 1, 0]


def during_receipt(page, handlers):
    row, calls = setup(page, handlers)
    pending = []
    handlers["PUT", INBOX + "/NOTICE/31/read"] = pending.append
    with page.expect_request(BASE + INBOX + "/NOTICE/31/read"):
        row.press("Enter")
    refresh = button(page, "알림 새로고침")
    expect(refresh).to_be_disabled()
    refresh.press("Enter")
    pending.pop().fulfill(status=403, json={})
    expect(refresh).to_be_enabled()
    expect(page).to_have_url(BASE + "/inbox")
    assert calls == [0]


def leave_during_refresh(page, handlers):
    setup(page, handlers)
    pending = []

    def read(route):
        if route.request.url == FIRST:
            return pending.append(route)
        route.fulfill(json=items(33))

    handlers["GET", INBOX] = read
    with page.expect_request(FIRST):
        button(page, "알림 새로고침").press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: req.url == FIRST):
        page.get_by_role("link", name="알림 설정", exact=True).press("Enter")
    pending.pop().abort()
    expect(page.get_by_text("등록된 기기")).to_be_visible()


run(refresh_keyboard, temporary_and_denied, latest_and_settings, during_receipt, leave_during_refresh)
