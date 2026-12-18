"""Role-specific profile card destinations against authenticated local fixtures."""
from urllib.parse import parse_qs, urlsplit

from isolated_web import BASE, DEMO, PROFILE, button, expect, login, run

ME = DEMO[PROFILE]["json"]["id"]
REQUESTS = "/api/errands/me"
HISTORY = REQUESTS + "/history"
SUMMARY = "/api/points/me/summary"
COMPLETED = "/me/errands/completed"
RETRY = "통계 다시 시도"


def entry(page, handlers, *, posts=0, completed=0):
    handlers["GET", SUMMARY] = lambda r: r.fulfill(json={
        "confirmedBalance": 6100, "communityPostCount": posts, "completedErrandCount": completed,
    })
    login(page, "/me")


def requested_posts(page, handlers):
    page_reads = []
    own = DEMO["/api/errands/8"]["json"]
    rows = [dict(own, id=500+i, title=f"요청 {i}", status="COMPLETED") for i in range(20)] + [own]

    def requested(route):
        query = parse_qs(urlsplit(route.request.url).query)
        n, size = int(query["page"][0]), int(query["size"][0])
        page_reads.append((n, size))
        route.fulfill(json={"content": rows[n*size:(n+1)*size], "number": n, "size": size,
                            "totalPages": (len(rows)+size-1)//size, "totalElements": len(rows)})

    handlers["GET", REQUESTS] = requested
    # Overlapping numeric IDs are distinct posts in the two boards.
    handlers["GET", "/community/posts"] = lambda r: r.fulfill(json=[
        {"id": 8, "authorId": ME, "title": "우리 반 소식", "content": "글"},
    ])
    entry(page, handlers, posts=1)
    expect(page.locator(".profilemetrics b")).to_have_text(["6,100", "0", "22"])
    assert page_reads == [(0, 1)]
    page.locator('.profilemetrics a[href="/me/posts"]').press("Enter")
    expect(page.locator(".postrow h3")).to_have_text("우리 반 소식")
    requested_tab = button(page, "요청한 심부름")
    requested_tab.click()
    expect(page.locator("main .row")).to_have_count(20)
    button(page, "다음").press("Enter")
    row = page.locator('main a[href="/errands/8"]')
    expect(row).to_be_focused()
    row.press("Enter")
    expect(page.locator("main article")).to_be_visible()
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/me/posts")
    expect(requested_tab).to_have_attribute("aria-pressed", "true")
    expect(row).to_be_visible()
    assert page_reads == [(0, 1), (0, 20), (1, 20), (1, 20)]
    button(page, "커뮤니티 글").click()
    expect(page.locator(".postrow h3")).to_have_text("우리 반 소식")
    page.locator("main a.back").click()
    expect(page.locator(".profilemetrics b")).to_have_text(["6,100", "0", "22"])
    page.get_by_role("link", name="내 심부름", exact=True).click()
    expect(page).to_have_url(BASE + "/me/errands")
    expect(requested_tab).to_have_attribute("aria-pressed", "true")
    expect(button(page, "활동 내역")).to_be_visible()
    expect(button(page, "내 신청")).to_be_visible()


def completed_and_return(page, handlers):
    calls = []
    item = dict(DEMO["/api/errands/8"]["json"], requesterId=102, performerId=ME,
                title="내가 완료한 일", status="COMPLETED")
    workflow = dict(DEMO["/api/errands/8/workflow"]["json"], requesterId=102, performerId=ME,
                    status="COMPLETED", workflowStatus="COMPLETED")
    handlers["GET", "/api/errands/8"] = lambda r: r.fulfill(json=item)
    handlers["GET", "/api/errands/8/workflow"] = lambda r: r.fulfill(json=workflow)

    def history(route):
        query = parse_qs(urlsplit(route.request.url).query)
        n = int(query["page"][0])
        assert query["size"] == ["100"]
        calls.append(n)
        rows = [dict(item, id=200+i, requesterId=ME, performerId=102, title="다른 사람이 완료") for i in range(99)]
        rows.append(dict(item, id=700, status="IN_PROGRESS", title="진행 중"))
        rows.extend(dict(item, id=900+i, title=f"완료 {i}") for i in range(20))
        rows.append(item)
        route.fulfill(json={"content": rows[n*100:(n+1)*100], "number": n,
                            "totalPages": 2, "totalElements": len(rows), "size": 100})

    handlers["GET", HISTORY] = history
    entry(page, handlers, completed=21)
    link = page.locator(f'.profilemetrics a[href="{COMPLETED}"]')
    expect(link).to_contain_text("21")
    assert not calls
    link.tap() if page.viewport_size["width"] < 700 else link.press("Enter")
    expect(page.locator("main .row")).to_have_count(20)
    expect(page.locator("main")).not_to_contain_text("다른 사람이 완료")
    expect(page.locator("main")).not_to_contain_text("진행 중")
    expect(button(page, "요청한 심부름")).to_have_count(0)
    button(page, "다음").click()
    row = page.locator("main .row")
    expect(row).to_contain_text("내가 완료한 일")
    assert calls == [0, 1]
    row.click()
    expect(page.locator("main article")).to_be_visible()
    page.locator("main a.back").press("Enter")
    expect(page).to_have_url(BASE + COMPLETED)
    expect(row).to_contain_text("내가 완료한 일")
    expect(button(page, "다음")).to_be_disabled()


def failed_and_zero(page, handlers):
    handlers["GET", REQUESTS] = lambda r: r.fulfill(status=503, json={})
    entry(page, handlers)
    expect(button(page, RETRY)).to_be_visible()
    expect(page.locator(".profilemetrics b")).to_have_text(["6,100", "0", "—"])
    handlers["GET", REQUESTS] = lambda r: r.fulfill(json={
        "content": [], "number": 0, "size": 1, "totalElements": 0, "totalPages": 0,
    })
    button(page, RETRY).click()
    expect(page.locator(".profilemetrics b")).to_have_text(["6,100", "0", "0"])
    handlers["GET", HISTORY] = lambda r: r.fulfill(status=503, json={})
    page.locator(f'.profilemetrics a[href="{COMPLETED}"]').click()
    expect(page.get_by_role("alert")).to_be_visible()
    handlers["GET", HISTORY] = lambda r: r.fulfill(json={"content": [], "number": 0, "totalPages": 0})
    button(page, "다시 시도").click()
    expect(page.get_by_text("수행을 완료한 심부름이 없어요.")).to_be_visible()


run(requested_posts, completed_and_return, failed_and_zero)
