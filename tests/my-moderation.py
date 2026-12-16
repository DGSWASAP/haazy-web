"""Author-only post moderation notices, using an isolated build and synthetic responses."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run

PATH = "/api/users/me/community-moderation"
VIEW = "/me/post-moderation"
BIG = 9223372036854775806
NOTICE = {
    "id": BIG, "postId": BIG + 1, "rule": "중복 게시", "reason": "같은 글이 여러 번 올라왔어요.\n문의해 주세요.",
    "createdAt": "2026-12-16T15:04:05Z", "restoredAt": None, "restoreReason": None,
}
RESTORED = {
    **NOTICE, "id": BIG - 1, "postId": BIG,
    "restoredAt": "2026-12-17T01:09:04Z", "restoreReason": "다른 모집 글로 확인됨",
}


def history(rows, page=0, total=None):
    total = len(rows) if total is None else total
    pages = (total + 19) // 20
    return dict(content=rows, page=page, size=20, totalPages=pages,
                totalElements=total, hasNext=page + 1 < pages)


def menu(page):
    page.get_by_role("link", name="게시글 조치 내역", exact=True).press("Enter")
    expect(page).to_have_url(BASE + VIEW)
    expect(page.get_by_role("heading", name="내 게시글 조치 내역")).to_be_visible()


def notices_and_inquiry(page, handlers):
    requests = []

    def respond(route):
        requests.append(parse_qs(urlsplit(route.request.url).query))
        route.fulfill(json=history([
            {**NOTICE, "hiddenBy": 777777, "canRestore": True},
            {**RESTORED, "restoredBy": 888888, "canRestore": False},
        ]))

    handlers["GET", PATH] = respond
    login(page, "/me")
    expect(page.get_by_role("link", name="게시글 조치 내역")).to_be_visible()
    assert not requests
    menu(page)
    notices = page.get_by_role("article")
    expect(notices).to_have_count(2)
    expect(notices.first).to_have_accessible_name(f"게시글 #{BIG + 1} 숨김 조치")
    expect(notices.first).to_contain_text(NOTICE["reason"])
    expect(notices.first).to_contain_text(NOTICE["rule"])
    expect(notices.first.locator("time")).to_have_attribute("datetime", NOTICE["createdAt"])
    expect(notices.first.locator("time")).to_contain_text("2026. 12. 17.")
    expect(notices.last).to_have_accessible_name(f"게시글 #{BIG} 복구됨")
    expect(notices.last).to_contain_text(RESTORED["restoreReason"])
    expect(notices.last.locator("time").last).to_have_attribute("datetime", RESTORED["restoredAt"])
    expect(notices.locator("a, button, img")).to_have_count(0)
    expect(page.locator("main")).not_to_contain_text("777777")
    expect(page.locator("main")).not_to_contain_text("888888")
    assert requests == [{"page": ["0"], "size": ["20"]}]
    page.get_by_role("link", name="조치에 대해 문의하기").press("Enter")
    expect(page.get_by_role("heading", name="내 문의", exact=True)).to_be_visible()
    page.go_back()
    expect(notices).to_have_count(2)
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/me")
    expect(notices).to_have_count(0)
    assert len(requests) == 2


def pagination(page, handlers):
    pages = []

    def respond(route):
        number = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        pages.append(number)
        rows = [RESTORED] if number else [{**NOTICE, "id": n + 1} for n in range(20)]
        route.fulfill(json=history(rows, number, 21))

    handlers["GET", PATH] = respond
    login(page, VIEW)
    notices = page.get_by_role("article")
    expect(notices).to_have_count(20)
    button(page, "다음").press("Enter")
    expect(notices).to_have_count(1)
    expect(notices.first).to_be_focused()
    expect(notices.first).to_contain_text("복구됨")
    expect(button(page, "다음")).to_be_disabled()
    button(page, "이전").press("Enter")
    expect(notices).to_have_count(20)
    expect(notices.first).to_be_focused()
    assert pages == [0, 1, 0]


def malformed_retry_and_empty(page, handlers):
    queue = [
        history([NOTICE], page=1),
        history([NOTICE, NOTICE]),
        history([{**RESTORED, "restoreReason": None}]),
        history([{**NOTICE, "createdAt": "invalid"}]),
        history([]),
    ]
    handlers["GET", PATH] = lambda r: r.fulfill(json=queue.pop(0))
    login(page, VIEW)
    for _ in range(4):
        expect(page.get_by_role("alert")).to_contain_text("게시글 조치 내역을 확인하지 못했습니다.")
        expect(page.get_by_role("article")).to_have_count(0)
        button(page, "다시 시도").press("Enter")
    expect(page.get_by_text("게시글 조치 내역이 없습니다.")).to_be_visible()
    expect(button(page, "다음")).to_have_count(0)
    assert not queue


def permission_change(page, handlers):
    handlers["GET", PATH] = lambda r: r.fulfill(json=history([NOTICE]))
    login(page, "/me")
    menu(page)
    expect(page.get_by_role("article")).to_be_visible()
    page.go_back()
    handlers["GET", PATH] = lambda r: r.fulfill(status=403, json={"message": "내역을 확인할 수 없어요."})
    menu(page)
    expect(page.get_by_role("alert")).to_contain_text("내역을 확인할 수 없어요.")
    expect(page.get_by_role("article")).to_have_count(0)
    handlers["GET", PATH] = lambda r: r.fulfill(status=401, json={})
    button(page, "다시 시도").press("Enter")
    expect(field(page, "학교 이메일")).to_be_visible()
    expect(page.locator("body")).not_to_contain_text(NOTICE["rule"])


def leave_while_pending(page, handlers):
    pending = []
    handlers["GET", PATH] = pending.append
    login(page, "/me")
    with page.expect_request(BASE + PATH + "*"):
        menu(page)
    with page.expect_event("requestfailed", predicate=lambda req: req.url.startswith(BASE + PATH)):
        page.go_back()
    pending.pop().abort()
    expect(page.get_by_role("heading", name="마이페이지")).to_be_visible()
    expect(page.get_by_role("article")).to_have_count(0)


def long_notice(page, handlers):
    handlers["GET", PATH] = lambda r: r.fulfill(json=history([
        {**RESTORED, "rule": "가" * 100, "reason": "a" * 1000, "restoreReason": "복" * 1000},
    ]))
    login(page, VIEW)
    entry = page.get_by_role("article")
    expect(entry).to_be_visible()
    assert entry.evaluate("el => el.scrollWidth <= el.clientWidth")
    page.get_by_role("link", name="조치에 대해 문의하기").focus()
    expect(page.get_by_role("link", name="조치에 대해 문의하기")).to_be_in_viewport()


def session_ended(page, handlers):
    pending = []
    handlers["GET", PATH] = pending.append
    login(page, "/me")
    with page.expect_request(BASE + PATH + "*"):
        menu(page)
    expect(page.locator("main .state")).to_be_visible()
    page.evaluate("sessionStorage.clear()")
    pending.pop().fulfill(json=history([NOTICE]))
    expect(field(page, "학교 이메일")).to_be_visible()
    expect(page.locator("body")).not_to_contain_text(NOTICE["reason"])


run(notices_and_inquiry, pagination, malformed_retry_and_empty, permission_change,
    leave_while_pending, long_notice, session_ended)
