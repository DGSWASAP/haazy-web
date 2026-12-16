"""Independent badge refresh with a busy page, route changes, and full inbox state."""
from isolated_web import BASE, DEMO, button, expect, field, login, run

PATH = "/api/users/me/notifications"
BADGE = BASE + PATH + "?page=0&size=1"
FULL = BASE + PATH + "?page=0&size=20"


def held(page, pending, *urls):
    # The request event can precede Playwright dispatching the route handler.
    for _ in range(10):
        if len(pending) >= len(urls):
            break
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => resolve()))")
    assert [r.request.url for r in pending] == list(urls)


def answer(page, route, new=False):
    until = page.evaluate("new Date(Date.now() + 15000).toISOString()") if new else None
    route.fulfill(json={**DEMO[route.request.url[len(BASE):]]["json"], "newUntil": until})


def delayed_badge(page, handlers):
    page.clock.install()
    pending = []
    handlers["GET", PATH] = pending.append
    login(page, "/login")
    search = field(page, "홈에서 검색")
    search.fill("지갑")
    bell = page.get_by_role("link", name="알림함 열기")
    expect(bell).to_have_accessible_description("")
    held(page, pending, BADGE)
    answer(page, pending.pop(), new=True)
    expect(bell).to_have_accessible_description("새 알림이 있어요.")
    expect(search).to_be_focused()
    page.clock.fast_forward(16000)
    expect(bell).to_have_accessible_description("")
    expect(search).to_have_value("지갑")
    assert not pending


def inbox_takes_over(page, handlers):
    pending = []
    handlers["GET", PATH] = pending.append
    login(page, "/login")
    bell = page.get_by_role("link", name="알림함 열기")
    expect(bell).to_be_visible()
    held(page, pending, BADGE)
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BADGE):
        with page.expect_request(FULL):
            bell.press("Enter")
    held(page, pending, BADGE, FULL)
    pending.pop(0).abort()
    answer(page, pending.pop(), new=True)
    expect(page.locator(".inboxrow").first).to_be_visible()
    expect(bell).to_have_accessible_description("새 알림이 있어요.")
    with page.expect_request(BADGE):
        page.go_back()
    held(page, pending, BADGE)
    pending.pop().fulfill(status=503, json={})
    expect(page.locator(".showcase .offer").first).to_be_visible()
    expect(bell).to_have_accessible_description("")
    assert not pending


def route_while_loading(page, handlers):
    pending = []
    handlers["GET", PATH] = pending.append
    login(page, "/login")
    bell = page.get_by_role("link", name="알림함 열기")
    expect(bell).to_be_visible()
    held(page, pending, BADGE)
    if page.viewport_size["width"] <= 900:
        button(page, "메뉴 열기").press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BADGE):
        with page.expect_request(BADGE):
            page.locator('.sidebar a[href="/notices"]').press("Enter")
    expect(page.locator('main a[href="/notices/1"]')).to_be_visible()
    held(page, pending, BADGE, BADGE)
    pending.pop(0).abort()
    answer(page, pending.pop(), new=True)
    expect(bell).to_have_accessible_description("새 알림이 있어요.")
    expect(page).to_have_url(BASE + "/notices")
    assert not pending


run(delayed_badge, inbox_takes_over, route_while_loading)
