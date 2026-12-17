"""Check the signed-in activity card against local summary and paginated detail fixtures."""
import secrets
from urllib.parse import parse_qs, urlsplit

from isolated_web import BASE, DEMO, PROFILE, button, expect, field, login, run

SUMMARY = "/api/points/me/summary"
POSTS = "/community/posts"
REQUESTED = "/api/errands/me"
HISTORY = REQUESTED + "/history"
TRANSACTIONS = "/api/points/me/transactions"
ME = DEMO[PROFILE]["json"]["id"]
STALE = {**DEMO[PROFILE]["json"], "grade": "BRONZE", "pointBalance": 0,
         "completedErrandCount": 0, "communityPostCount": 0}
TOTALS = {**DEMO[SUMMARY]["json"], "completedErrandCount": 1, "communityPostCount": 2}
REFRESH = "내 정보 새로고침"
RETRY = "통계 다시 시도"


def request_count(route, total=0):
    assert parse_qs(urlsplit(route.request.url).query) == {"page": ["0"], "size": ["1"]}
    route.fulfill(json={"number": 0, "size": 1, "totalPages": total, "totalElements": total,
                        "content": [{"id": 1, "requesterId": ME}] if total else []})


def values(page, *expected):
    expect(page.locator(".profilemetrics b")).to_have_text(list(expected))


def entry_and_refresh(page, handlers):
    handlers["GET", REQUESTED] = request_count
    requests = []
    page.on("request", lambda r: requests.append(urlsplit(r.url).path))
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=STALE)
    pending = []
    handlers["GET", SUMMARY] = pending.append
    with page.expect_request(BASE + SUMMARY):
        login(page, "/me")
    values(page, "—", "—", "—")
    expect(button(page, RETRY)).to_have_count(0)
    pending.pop().fulfill(json=TOTALS)
    values(page, "12,400", "1", "2")
    assert requests.count(SUMMARY) == 1
    assert requests.count(REQUESTED) == 1
    assert not set(requests).intersection({POSTS, HISTORY, TRANSACTIONS, "/api/errands"})
    refresh = button(page, REFRESH)
    with page.expect_request(BASE + SUMMARY):
        refresh.press("Enter")
    expect(refresh).to_be_disabled()
    refresh.dispatch_event("click")
    values(page, "—", "—", "—")
    pending.pop().fulfill(json={"confirmedBalance": 0, "completedErrandCount": 0, "communityPostCount": 0})
    values(page, "0", "0", "0")
    expect(refresh).to_be_enabled()
    expect(button(page, RETRY)).to_have_count(0)
    assert requests.count(SUMMARY) == requests.count(REQUESTED) == requests.count(PROFILE) == 2


def partial_and_retry(page, handlers):
    handlers["GET", REQUESTED] = request_count
    handlers["GET", SUMMARY] = lambda r: r.fulfill(status=503, json={})
    login(page, "/me")
    retry = button(page, RETRY)
    expect(retry).to_be_visible()
    values(page, "—", "—", "—")
    for response, expected in [
        ({"confirmedBalance": 100, "completedErrandCount": -1}, ("100", "—", "—")),
        ({"confirmedBalance": None, "completedErrandCount": 0, "communityPostCount": 209}, ("—", "0", "209")),
        ({"confirmedBalance": 2**53, "completedErrandCount": 8, "communityPostCount": "9"}, ("—", "8", "—")),
        (TOTALS, ("12,400", "1", "2")),
    ]:
        handlers["GET", SUMMARY] = lambda r: r.fulfill(json=response)
        retry.press("Enter")
        values(page, *expected)
    expect(retry).to_have_count(0)
    handlers["GET", SUMMARY] = lambda r: r.fulfill(status=503, json={})
    button(page, REFRESH).click()
    expect(retry).to_be_visible()
    values(page, "—", "—", "—")
    expect(page.locator(".profilemetrics a")).to_have_count(3)


def detail_and_return(page, handlers):
    totals = dict(TOTALS)
    handlers["GET", REQUESTED] = lambda r: request_count(r, 19)
    post_pages, history_pages = [], []

    def posts(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        post_pages.append(n)
        rows = [dict(id=i, authorId=ME if i in (1, 102) else ME + 1,
                     title=f"합성 글 {i}", content="본문") for i in range(1, 103)]
        route.fulfill(json=rows[100*n:100*(n+1)])

    def history(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        history_pages.append(n)
        # Only the final row was both performed by this member and completed.
        rows = [dict(id=i, title=f"활동 {i}", price=100, requesterId=ME if i < 20 else ME + 1,
                     performerId=ME + 1 if i < 20 else ME,
                     status="IN_PROGRESS" if 20 <= i <= 100 else "COMPLETED") for i in range(1, 102)]
        route.fulfill(json=dict(content=rows[n*100:(n+1)*100], number=n, size=100, totalPages=2, totalElements=101))

    handlers["GET", PROFILE] = lambda r: r.fulfill(json=STALE)
    handlers["GET", SUMMARY] = lambda r: r.fulfill(json=totals)
    handlers["GET", POSTS] = posts
    handlers["GET", HISTORY] = history
    handlers["GET", TRANSACTIONS] = lambda r: r.fulfill(json={
        "content": [{"id": 1, "amount": -50}], "number": 0, "totalPages": 3,
    })
    login(page, "/me")
    values(page, "12,400", "1", "21")
    assert not post_pages and not history_pages
    page.locator('.profilemetrics a[href="/me/posts"]').click()
    expect(page.locator(".postrow h3")).to_have_text(["합성 글 1", "합성 글 102"])
    assert post_pages == [0, 1]
    totals["communityPostCount"] = 3
    page.go_back()
    values(page, "12,400", "1", "22")
    page.locator('.profilemetrics a[href="/me/errands/completed"]').press("Enter")
    expect(page.get_by_role("heading", name="완료한 심부름")).to_be_visible()
    expect(page.locator("main .panel .row")).to_have_count(1)
    expect(page.locator("main .panel .row")).to_contain_text("활동 101")
    totals["completedErrandCount"] = 2
    page.locator("main a.back").click()
    values(page, "12,400", "2", "22")
    page.locator('.profilemetrics a[href="/me/points"]').click()
    expect(page.locator(".stats strong").nth(1)).to_have_text("12,400 P")
    expect(page.locator(".rowend")).to_have_text("-50 P")
    totals["confirmedBalance"] = 12450
    page.locator("main a.back").click()
    values(page, "12,450", "2", "22")
    assert post_pages == [0, 1] and history_pages == [0, 1]


def late_and_switch(page, handlers):
    delayed_counts = []
    handlers["GET", REQUESTED] = delayed_counts.append
    pending = []
    handlers["GET", SUMMARY] = pending.append
    handlers["POST", "/auth/user/logout/current"] = lambda r: r.fulfill(status=204)
    with page.expect_request(BASE + SUMMARY), page.expect_request(BASE + REQUESTED + "?*"):
        login(page, "/me")
    with page.expect_request(BASE + SUMMARY), page.expect_request(BASE + REQUESTED + "?*"):
        page.get_by_role("link", name="계정 설정", exact=True).click()
    expect(page.locator(".settingslayout")).to_be_visible()
    values(page, "—", "—", "—")
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    button(page, "로그아웃").click()
    handlers["GET", REQUESTED] = request_count
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={**STALE, "id": ME + 1, "nickname": "두번째"})
    handlers["GET", SUMMARY] = lambda r: r.fulfill(json={**TOTALS, "confirmedBalance": 500})
    field(page, "학교 이메일").fill("second@example.invalid")
    field(page, "비밀번호").fill(secrets.token_hex(12))
    button(page, "로그인").click()
    page.locator(".accountlink").click()
    expect(page.locator(".profilecard h2")).to_have_text("두번째")
    values(page, "500", "1", "2")
    assert len(pending) == len(delayed_counts) == 2
    for route in reversed(delayed_counts):
        request_count(route, 77)
    for late in reversed(pending):
        late.fulfill(json={**TOTALS, "communityPostCount": 888})
    page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    values(page, "500", "1", "2")


run(entry_and_refresh, partial_and_retry, detail_and_return, late_and_switch)
