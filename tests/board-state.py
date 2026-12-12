"""Local board requests, page order, partial failures and search across the three layouts."""
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ERRANDS = "/api/errands"
LOST = "/lost/items"
COMMUNITY = "/community/posts"
ERRAND = DEMO[ERRANDS + "?page=0&size=12"]["json"]["content"][0]
ITEM = DEMO[LOST + "?page=0&size=100"]["json"][0]


def pages(page, handlers):
    calls = []
    rows = [{**ERRAND, "id": i + 1, "photos": [], "title": "심부름 " + str(i + 1)} for i in range(41)]

    def read(route):
        query = parse_qs(urlsplit(route.request.url).query)
        n = int(query["page"][0])
        calls.append((n, query.get("keyword", [""])[0]))
        route.fulfill(json={"content": rows[n * 12:(n + 1) * 12], "number": n, "totalPages": 4})

    handlers["GET", ERRANDS] = read
    handlers["GET", LOST] = lambda r: r.fulfill(json=[])
    login(page, "/explore")
    cards = page.locator(".boardtiles .offer")
    for i in range(4):
        if i:
            button(page, "다음").click()
        expect(cards.first.locator("h3")).to_have_text("심부름 " + str(12 * i + 1))
        expect(cards).to_have_count(5 if i == 3 else 12)
    assert calls == [(i, "") for i in range(4)]
    field(page, "검색").press_sequentially("abcde")
    expect(cards.first.locator("h3")).to_have_text("심부름 1")
    assert calls[4:] == [(0, "abcde")]


def local_filters(page, handlers):
    def posts(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        route.fulfill(json=[{"id": 6 if n else 20 + i, "title": "두 번째" if n else "첫 번째", "content": "본문"}
                            for i in range(1 if n else 12)])

    handlers["GET", COMMUNITY] = posts
    login(page, "/community")
    button(page, "다음").click()
    expect(page.locator(".postrow h3")).to_have_text("두 번째")
    field(page, "검색").fill("  두 번째 ")
    expect(page.locator(".pager span")).to_have_text("2페이지")
    expect(page.locator(".postrow")).to_have_count(1)
    photo, other = DEMO[COMMUNITY + "/6"]["json"]["imageUrls"]
    requests = []
    page.on("request", lambda request: requests.append(urlsplit(request.url).path))
    handlers["GET", photo] = lambda r: r.fulfill(status=503, json={})
    page.locator(".postrow").click()
    expect(page.locator(".gallery img")).to_have_count(1)
    del handlers["GET", photo]
    page.get_by_role("button", name=re.compile("사진 1 다시 불러오기")).click()
    expect(page.locator(".gallery img")).to_have_count(2)
    assert requests.count(photo) == 2 and requests.count(other) == 1
    page.locator("main a.back").click()
    expect(page.locator(".pager span")).to_have_text("2페이지")
    expect(field(page, "검색")).to_have_value("  두 번째 ")
    field(page, "검색").fill("세 번째")
    expect(page.get_by_text("검색 결과가 없어요.")).to_be_visible()

    reads = []

    def lost(route):
        reads.append(1)
        route.fulfill(json=[{**ITEM, "content": "필통 ABC", "photos": []}])

    handlers["GET", LOST] = lost
    handlers["GET", ERRANDS] = lambda r: r.fulfill(json=[
        {**ERRAND, "id": i + 1, "status": status, "photos": []}
        for i, status in enumerate(["IN_PROGRESS", "MATCHING", "UNDER_REVIEW"])
    ])
    page.goto(BASE + "/")
    expect(page.locator(".offerlist .offer")).to_have_count(1)
    field(page, "홈에서 검색").fill("abc")
    expect(page.locator(".homeview a[href^='/lost/']")).to_have_count(1)
    page.locator(".homeview a[href='/lost']").click()
    field(page, "검색").fill(" abc ")
    expect(page.locator(".foundcard")).to_have_count(1)
    assert len(reads) == 1


def partial_failure(page, handlers):
    handlers["GET", LOST] = lambda r: r.fulfill(status=503, json={})
    login(page, "/explore")
    expect(page.locator(".boardtiles .offer").first).to_be_visible()
    expect(page.locator("main [role=alert]")).to_contain_text("분실물")
    del handlers["GET", LOST]
    button(page, "다시 시도").click()
    expect(page.locator(".foundcard").first).to_be_visible()
    expect(page.locator("main [role=alert]")).to_have_count(0)


run(pages, local_filters, partial_failure)
