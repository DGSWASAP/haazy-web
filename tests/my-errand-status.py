"""Filter each existing page on the correct status field. No additional list request."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, button, login, run

PATH = "/api/errands/me"
APPLIED = PATH + "/applications"
HISTORY = PATH + "/history"
FILTER = "현재 페이지 상태"


def result(rows, page=0, pages=1):
    return dict(content=rows, page=page, totalPages=pages, hasNext=page + 1 < pages)


def requests_and_history(page, handlers):
    queries = []

    def read(route):
        url = urlsplit(route.request.url)
        if url.path == PATH and parse_qs(url.query)["size"] == ["1"]:
            return route.fulfill(json={"content": [], "size": 1, "number": 0, "totalElements": 0, "totalPages": 0})
        queries.append((url.path, parse_qs(url.query)))
        route.fulfill(json=result([
            {"id": 7, "title": "신청자 모집", "price": 20, "status": "MATCHING"},
            {"id": 8, "title": "검토 중인 심부름", "price": 100,
             "status": "IN_PROGRESS", "workflowStatus": "UNDER_REVIEW"},
            {"id": 9, "title": "이전 서버 상태", "price": 0, "status": "OTHER"},
        ]))

    handlers["GET", PATH] = read
    handlers["GET", HISTORY] = read
    login(page, "/me")
    page.get_by_role("link", name="내 심부름").press("Enter")
    menu = page.get_by_role("combobox", name=FILTER, exact=True)
    rows = page.locator("main .panel .row")
    expect(rows).to_have_count(3)
    expect(rows.last).to_contain_text("상태 확인 필요")
    menu.select_option("UNDER_REVIEW")
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text("검토중")
    expect(rows.first).to_contain_text("100 P")
    expect(rows.first).to_have_attribute("href", "/errands/8")
    menu.select_option("IN_PROGRESS")
    expect(rows).to_have_count(0)
    menu.select_option("MATCHING")
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text("신청자 모집")
    assert len(queries) == 1
    button(page, "활동 내역").press("Enter")
    expect(menu).to_have_value("")
    expect(rows).to_have_count(3)
    menu.select_option("UNDER_REVIEW")
    expect(rows).to_have_count(1)
    assert queries == [(path, {"page": ["0"], "size": ["20"]}) for path in [PATH, HISTORY]]


def applications_and_paging(page, handlers):
    pages = []

    def read(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        pages.append(n)
        route.fulfill(json=result([{
            "id": 100 + n, "errandId": 5, "errandTitle": f"심부름 {n + 1}", "message": "도울게요",
            "status": ["SELECTED", "REJECTED", "SELECTED"][n], "workflowStatus": "IN_PROGRESS",
        }], n, 3))

    handlers["GET", APPLIED] = read
    login(page, "/me/errands")
    tab = button(page, "내 신청")
    tab.press("Enter")
    menu = page.get_by_role("combobox", name=FILTER, exact=True)
    expect(menu.locator("option")).to_have_text(["전체", "신청 중", "신청 철회", "선정", "미선정"])
    menu.select_option("SELECTED")
    rows = page.locator("main .panel .row")
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text("도울게요")
    expect(rows.first).to_contain_text("선정")
    button(page, "다음").press("Enter")
    expect(rows).to_have_count(0)
    expect(page.get_by_text("현재 페이지에 이 상태의 내역이 없어요.")).to_be_focused()
    expect(button(page, "다음")).to_be_enabled()
    button(page, "다음").press("Enter")
    expect(rows.first).to_be_focused()
    expect(rows.first).to_contain_text("심부름 3")
    expect(rows.first).to_have_attribute("href", "/errands/5")
    assert pages == [0, 1, 2]
    rows.first.press("Enter")
    page.locator("main a.back").press("Enter")
    expect(tab).to_have_attribute("aria-pressed", "true")
    expect(menu).to_have_value("SELECTED")
    expect(rows.first).to_contain_text("심부름 3")
    menu.select_option("WITHDRAWN")
    expect(rows).to_have_count(0)
    menu.select_option("")
    expect(rows).to_have_count(1)
    assert pages == [0, 1, 2, 2]


def switch_while_loading(page, handlers):
    held = []
    handlers["GET", HISTORY] = held.append
    handlers["GET", APPLIED] = lambda r: r.fulfill(json=result([
        {"id": 5, "errandId": 17, "errandTitle": "새 탭", "status": "WITHDRAWN"},
    ]))
    login(page, "/me/errands")
    with page.expect_request(BASE + HISTORY + "*"):
        button(page, "활동 내역").click()
    page.get_by_role("combobox", name=FILTER, exact=True).select_option("COMPLETED")
    with page.expect_event("requestfailed", predicate=lambda req: req.url.startswith(BASE + HISTORY)):
        button(page, "내 신청").click()
    held.pop().abort()
    expect(page.get_by_role("combobox", name=FILTER, exact=True)).to_have_value("")
    expect(page.locator("main .panel .row strong")).to_have_text("새 탭")
    expect(page.locator("main .panel .rowend")).to_have_text("신청 철회")


def error_and_retry(page, handlers):
    handlers["GET", PATH] = lambda r: r.fulfill(status=503, json={})
    login(page, "/me/errands")
    expect(page.get_by_role("alert")).to_be_visible()
    page.get_by_role("combobox", name=FILTER, exact=True).select_option("CANCELLED")
    handlers["GET", PATH] = lambda r: r.fulfill(json=result([
        {"id": 7, "title": "다시 받은 취소 건", "price": 60, "status": "CANCELLED"},
        {"id": 8, "title": "완료 건", "price": 100, "status": "COMPLETED"},
    ]))
    button(page, "다시 시도").press("Enter")
    expect(page.locator("main .panel .row strong")).to_have_text(["다시 받은 취소 건"])
    expect(page.get_by_role("combobox", name=FILTER, exact=True)).to_have_value("CANCELLED")


run(requests_and_history, applications_and_paging, switch_while_loading, error_and_retry)
