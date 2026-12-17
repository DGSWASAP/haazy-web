"""Refresh the lists in view without reloading the page or resetting the active query."""
from collections import Counter
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

LOST = "/lost/items"
ERRANDS = "/api/errands"
COMMUNITY = "/community/posts"
NOTICES = "/api/notices"
ERRAND = DEMO[ERRANDS + "?page=0&size=12"]["json"]["content"][0]
ITEM = DEMO[LOST + "?page=0&size=100"]["json"][0]


def home(page, handlers):
    reads = Counter()
    pending = []

    def response(route):
        path = urlsplit(route.request.url).path
        reads[path] += 1
        if path == LOST:
            if reads[path] == 1:
                return route.fulfill(json=[{**ITEM, "title": "학교 가방", "photos": []}])
            return pending.append(route)
        if path == ERRANDS:
            return route.fulfill(json={
                "number": 0, "totalPages": 1,
                "content": [{**ERRAND, "title": f"학교 심부름 {reads[path]}", "photos": []}],
            })
        if path == COMMUNITY:
            return route.fulfill(json=[{"id": 10, "content": "합성", "title": f"학교 소식 {reads[path]}"}])
        route.fulfill(json={"page": 0, "size": 2, "hasNext": False, "content": [],
                            "totalPages": 0, "totalElements": 0})

    sources = [ERRANDS, LOST, COMMUNITY, NOTICES]
    for path in sources:
        handlers["GET", path] = response
    login(page, "/login")
    refresh = button(page, "홈 목록 새로고침")
    expect(refresh).to_have_attribute("aria-busy", "false")
    query = field(page, "홈에서 검색")
    query.fill("학교")
    expect(page.get_by_text("학교 가방", exact=True)).to_be_visible()
    assert reads == Counter(sources)
    with page.expect_request(BASE + LOST + "*"):
        refresh.press("Enter")
    expect(refresh).to_have_attribute("aria-busy", "true")
    refresh.press("Enter")
    expect(page.get_by_text("학교 소식 2", exact=True)).to_be_visible()
    expect(page.get_by_text("학교 가방", exact=True)).to_be_visible()
    pending.pop().fulfill(json=[{**ITEM, "title": "학교 가방 수정", "photos": []}])
    expect(refresh).to_have_attribute("aria-busy", "false")
    expect(refresh).to_be_focused()
    expect(query).to_have_value("학교")
    expect(page.get_by_text("학교 가방 수정", exact=True)).to_be_visible()
    assert reads == Counter(sources * 2)


def selected_source(page, handlers):
    counts = Counter()
    lost = [{**ITEM, "title": "합성 분실물", "photos": []}]

    def items(route):
        counts[LOST] += 1
        if counts[LOST] == 2:
            return route.fulfill(status=503, json={})
        if counts[LOST] == 4:
            return route.fulfill(status=403, json={})
        route.fulfill(json=lost)

    def errands(route):
        counts[ERRANDS] += 1
        route.fulfill(json={"content": [], "number": 0, "totalPages": 0})

    handlers["GET", LOST] = items
    handlers["GET", ERRANDS] = errands
    login(page, "/explore")
    card = page.locator(".foundcard h3")
    expect(card).to_have_text("합성 분실물")
    button(page, "분실물").press("Enter")
    field(page, "검색").fill("합성")
    refresh = button(page, "전체보기 목록 새로고침")
    refresh.click()
    expect(page.get_by_text("분실물 새로고침에 실패했어요.", exact=True)).to_be_visible()
    expect(card).to_have_text("합성 분실물")
    lost[0]["title"] = "합성 물건"
    refresh.click()
    expect(card).to_have_text("합성 물건")
    expect(field(page, "검색")).to_have_value("합성")
    expect(button(page, "분실물")).to_have_attribute("aria-pressed", "true")
    refresh.click()
    expect(page.locator("main [role=alert]")).to_contain_text("분실물 목록을 불러오지 못했어요.")
    expect(card).to_have_count(0)
    assert counts == Counter({LOST: 4, ERRANDS: 1})


def refresh_second_page(page, handlers):
    requests = []
    rows = [{**ERRAND, "photos": [], "id": i + 1, "title": f"합성 요청 {i}"}
            for i in range(15)]

    def errands(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        requests.append(index)
        route.fulfill(json={"content": rows[index * 12:(index + 1) * 12],
                            "number": index, "totalPages": 2})

    handlers["GET", ERRANDS] = errands
    handlers["GET", LOST] = lambda r: r.fulfill(json=[])
    login(page, "/explore")
    button(page, "다음").press("Enter")
    titles = page.locator(".boardtiles .offer h3")
    expect(titles.first).to_have_text("합성 요청 12")
    assert requests == [0, 1]
    rows[0]["title"] = "바뀐 첫 요청"
    rows[12]["title"] = "바뀐 다음 요청"
    button(page, "전체보기 목록 새로고침").press("Enter")
    expect(titles.first).to_have_text("바뀐 다음 요청")
    expect(page.locator(".pager span")).to_have_text("2페이지")
    assert requests == [0, 1, 0, 1]
    button(page, "이전").press("Enter")
    expect(titles.first).to_have_text("바뀐 첫 요청")
    assert requests == [0, 1, 0, 1, 0]


def cancel_on_exit(page, handlers):
    pending = []
    login(page, "/login")
    refresh = button(page, "홈 목록 새로고침")
    expect(refresh).to_have_attribute("aria-busy", "false")
    handlers["GET", LOST] = pending.append
    with page.expect_request(BASE + LOST + "*"):
        refresh.press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: urlsplit(req.url).path == LOST):
        page.locator('.homeview a[href="/community"]').first.click()
    pending.pop().abort()
    expect(page.locator(".communitylist .postrow").first).to_be_visible()


run(home, selected_source, refresh_second_page, cancel_on_exit)
