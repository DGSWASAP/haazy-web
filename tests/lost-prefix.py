"""Read enough for previews without losing deep hits, page boundaries or retry."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

LOST = "/lost/items"
ITEM = DEMO[LOST + "?page=0&size=100"]["json"][0]
ERRANDS = "/api/errands"
ERRAND = DEMO[ERRANDS + "?page=0&size=12"]["json"]["content"][0]


def row(i):
    return {
        **ITEM, "id": 10000 - i, "photos": [], "title": f"합성 물건 {i}",
        "location": "보건실" if i == 300 else "강당",
        "createdAt": f"2026-12-01T10:00:00.{999999999 - i:09}Z",
    }


def lists(handlers, load, errands=()):
    calls = []

    def read(route):
        query = parse_qs(urlsplit(route.request.url).query)
        page = int(query["page"][0])
        assert query == {"page": [str(page)], "size": ["100"]}
        calls.append(page)
        result = load(page)
        if isinstance(result, int):
            route.fulfill(status=result, json={})
        else:
            route.fulfill(json=result)

    handlers["GET", LOST] = read
    handlers["GET", ERRANDS] = lambda r: r.fulfill(json={
        "content": list(errands), "number": 0, "totalPages": int(bool(errands)),
    })
    return calls


def home_and_search(page, handlers):
    rows = [row(i) for i in range(301)]
    calls = lists(handlers, lambda p: rows[p*100:(p+1)*100])
    login(page, "/login")
    results = page.locator('.homeview a[href^="/lost/"]')
    expect(results).to_have_count(3)
    assert calls == [0]
    field(page, "홈에서 검색").fill("보건실")
    expect(results).to_have_count(1)
    expect(results).to_contain_text("합성 물건 300")
    field(page, "홈에서 검색").fill("")
    expect(results).to_have_count(3)
    page.locator('.homeview a[href="/lost"]').click()
    expect(page.locator(".foundcard")).to_have_count(301)
    assert calls == [0, 1, 2, 3]


def exact_boundary(page, handlers):
    # One tied errand precedes the 100 lost items. The last batch is empty.
    rows = [row(i) for i in range(100)]
    tied = {**ERRAND, "photos": [], "createdAt": rows[0]["createdAt"]}
    calls = lists(handlers, lambda p: [] if p else rows, [tied])
    login(page, "/explore")
    cards = page.locator(".boardtiles .offer")
    expect(cards).to_have_count(12)
    expect(cards.first.locator("h3")).to_have_text(tied["title"])
    for p in range(1, 9):
        assert calls == [0]
        button(page, "다음").click()
        expect(cards.first.locator("h3")).to_have_text(f"합성 물건 {p * 12 - 1}")
        expect(cards.first).to_be_focused()
    expect(cards).to_have_count(5)
    expect(button(page, "다음")).to_be_disabled()
    assert calls == [0, 1]
    button(page, "이전").press("Enter")
    expect(cards.first.locator("h3")).to_have_text("합성 물건 83")


def open_pending_tail(page, handlers):
    rows = [row(i) for i in range(301)]
    # A repeated boundary ID means the next offset is not content.length / 100.
    batches = [rows[:100], rows[99:199], rows[199:299], rows[299:]]
    calls = lists(handlers, lambda p: batches[p])
    pending = []
    original = handlers["GET", LOST]

    def read(route):
        if parse_qs(urlsplit(route.request.url).query)["page"] == ["2"]:
            calls.append(2)
            pending.append(route)
        else:
            original(route)

    handlers["GET", LOST] = read
    login(page, "/explore")
    cards = page.locator(".boardtiles .foundcard")
    expect(cards).to_have_count(12)
    button(page, "분실물").press("Enter")
    for n in range(1, 8):
        button(page, "다음").press("Enter")
        expect(cards.first.locator("h3")).to_have_text(f"합성 물건 {n * 12}")
    with page.expect_request(BASE + LOST + "?page=2&size=100"):
        button(page, "다음").press("Enter")
    expect(cards.first.locator("h3")).to_have_text("합성 물건 96")
    expect(cards.first).to_be_focused()
    expect(cards.last.locator("h3")).to_have_text("합성 물건 107")
    expect(button(page, "다음")).to_be_enabled()
    assert calls == [0, 1, 2]
    return cards, pending.pop(), calls, batches[2]


def preview_then_search(page, handlers):
    cards, tail, calls, rows = open_pending_tail(page, handlers)
    field(page, "검색").fill("보건실")
    expect(cards).to_have_count(0)
    expect(page.get_by_text("검색 결과가 없어요.")).to_have_count(0)
    tail.fulfill(json=rows)
    expect(cards.locator("h3")).to_have_text("합성 물건 300")
    assert calls == [0, 1, 2, 3]


def tail_after_preview_denied(page, handlers):
    cards, tail, calls, _ = open_pending_tail(page, handlers)
    tail.fulfill(status=403, json={})
    expect(page.locator("main [role=alert]")).to_contain_text("분실물 목록을 불러오지 못했어요.")
    expect(cards).to_have_count(0)
    assert calls == [0, 1, 2]


def preview_then_exit(page, handlers):
    page.clock.install()
    cards, tail, calls, _ = open_pending_tail(page, handlers)
    second = BASE + LOST + "?page=2&size=100"
    with page.expect_event("requestfailed", predicate=lambda req: req.url == second):
        button(page, "심부름").press("Enter")
    tail.abort()
    expect(cards).to_have_count(0)
    handlers["GET", LOST] = lambda r: r.fulfill(json=[row(777)])
    page.clock.fast_forward(3100)
    button(page, "분실물").press("Enter")
    expect(cards).to_have_count(1)
    expect(cards.locator("h3")).to_have_text("합성 물건 777")
    assert calls == [0, 1, 2]


def preview_then_retry(page, handlers):
    cards, tail, calls, _ = open_pending_tail(page, handlers)
    tail.fulfill(status=503, json={})
    expect(page.locator("main [role=alert]")).to_contain_text("분실물 목록을 불러오지 못했어요.")
    expect(cards).to_have_count(0)
    rows = [row(i) for i in range(101)]
    after = lists(handlers, lambda p: rows[p*100:(p+1)*100])
    button(page, "다시 시도").press("Enter")
    expect(cards).to_have_count(5)
    expect(button(page, "다음")).to_be_disabled()
    assert calls == [0, 1, 2] and after == [0, 1]


def expired_deep_page(page, handlers):
    page.clock.install()
    rows = [row(i) for i in range(201)]
    calls = lists(handlers, lambda p: rows[p*100:(p+1)*100])
    login(page, "/explore")
    cards = page.locator(".boardtiles .foundcard h3")
    expect(cards).to_have_count(12)
    button(page, "분실물").press("Enter")
    for n in range(1, 17):
        if n in (8, 16):
            page.clock.fast_forward(3100)
        button(page, "다음").press("Enter")
        expect(cards.first).to_have_text(f"합성 물건 {n * 12}")
    expect(cards).to_have_count(9)
    expect(button(page, "다음")).to_be_disabled()
    assert calls == [0, 0, 1, 2]


def growing_target(page, handlers):
    rows = [row(i) for i in range(301)]
    calls = lists(handlers, lambda p: rows[p*100:(p+1)*100])
    login(page, "/explore")
    cards = page.locator(".boardtiles .foundcard")
    expect(cards).to_have_count(12)
    button(page, "분실물").press("Enter")
    for n in range(1, 8):
        button(page, "다음").press("Enter")
        expect(cards.first.locator("h3")).to_have_text(f"합성 물건 {n * 12}")
    assert calls == [0]
    pending = []
    original = handlers["GET", LOST]

    def hold(route):
        if parse_qs(urlsplit(route.request.url).query)["page"] == ["1"]:
            calls.append(1)
            pending.append(route)
        else:
            original(route)

    handlers["GET", LOST] = hold
    with page.expect_request(BASE + LOST + "?page=1&size=100"):
        button(page, "다음").press("Enter")
    field(page, "검색").fill("보건실")
    pending.pop().fulfill(json=rows[100:200])
    expect(cards.locator("h3")).to_have_text("합성 물건 300")
    assert calls == [0, 1, 2, 3]


def duplicate_and_search(page, handlers):
    rows = [row(i) for i in range(100)]
    calls = lists(handlers, lambda p: [rows[-1], row(300)] if p else rows)
    login(page, "/explore")
    expect(page.locator(".foundcard")).to_have_count(12)
    button(page, "분실물").click()
    assert calls == [0]
    field(page, "검색").fill("보건실")
    expect(page.locator(".foundcard h3")).to_have_text("합성 물건 300")
    field(page, "검색").fill("")
    page.locator('.boardtiles a[href="/lost/10000"]').wait_for()
    assert calls == [0, 1]
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    page.locator('.sidebar a[href="/lost"]').first.press("Enter")
    expect(page.locator(".foundcard")).to_have_count(101)
    assert calls == [0, 1]


def expired_search(page, handlers):
    page.clock.install()
    rows = [row(i) for i in range(100)]
    calls = lists(handlers, lambda p: [row(300)] if p else rows)
    login(page, "/login")
    results = page.locator('.homeview a[href^="/lost/"]')
    expect(results).to_have_count(3)
    page.clock.fast_forward(3100)
    rows[:] = [{**row(1), "location": "보건실"}]
    field(page, "홈에서 검색").fill("보건실")
    expect(results).to_have_count(1)
    expect(results).to_contain_text("합성 물건 1")
    assert calls == [0, 0]


def update_same_card(page, handlers):
    page.clock.install()
    original = {**row(1), "type": "LOST", "status": "SEARCHING"}
    calls = lists(handlers, lambda p: [original])
    login(page, "/lost")
    card = page.locator('.boardtiles a[href="/lost/9999"]')
    expect(card.locator("h3")).to_have_text("합성 물건 1")
    field(page, "검색").fill("합성")
    expect(card.locator("small")).to_have_text("찾는 중")
    assert calls == [0]
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    page.locator('.sidebar a[href="/community"]').first.click()
    expect(page.locator(".communitylist .postrow").first).to_be_visible()
    page.clock.fast_forward(3100)
    pending = []
    handlers["GET", LOST] = pending.append
    with page.expect_request(BASE + LOST + "?page=0&size=100"):
        page.go_back()
    expect(card.locator("h3")).to_have_text("합성 물건 1")
    card.focus()
    pending[0].fulfill(json=[{
        **original, "title": "합성 물건 수정", "location": "새 강당", "status": "COMPLETED",
    }])
    expect(card.locator("h3")).to_have_text("합성 물건 수정")
    expect(card.locator(".offerloc")).to_have_text("새 강당")
    expect(card.locator("small")).to_have_text("찾았어요")
    expect(card).to_be_focused()
    expect(field(page, "검색")).to_have_value("합성")


def tail_retry(page, handlers):
    rows = [row(i) for i in range(100)]
    calls = lists(handlers, lambda p: 503 if p else rows)
    login(page, "/lost")
    expect(page.locator("main [role=alert]")).to_contain_text("서비스를 일시적으로")
    expect(button(page, "다시 시도")).to_be_visible()
    expect(page.locator(".foundcard")).to_have_count(0)
    rows[:] = [row(11)]
    button(page, "다시 시도").press("Enter")
    expect(page.locator(".foundcard h3")).to_have_text("합성 물건 11")
    assert calls == [0, 1, 0]


def tail_denied(page, handlers):
    rows = [row(i) for i in range(100)]
    calls = lists(handlers, lambda p: 403 if p else rows)
    login(page, "/login")
    results = page.locator('.homeview a[href^="/lost/"]')
    expect(results).to_have_count(3)
    field(page, "홈에서 검색").fill("보건실")
    expect(page.locator("main [role=alert]")).to_be_visible()
    field(page, "홈에서 검색").fill("")
    expect(results).to_have_count(0)
    assert calls == [0, 1]


def cancel_search_on_exit(page, handlers):
    rows = [row(i) for i in range(100)]
    calls = lists(handlers, lambda p: rows)
    login(page, "/login")
    expect(page.locator('.homeview a[href^="/lost/"]')).to_have_count(3)
    assert calls == [0]
    pending = []
    handlers["GET", LOST] = pending.append
    second = BASE + LOST + "?page=1&size=100"
    with page.expect_request(second):
        field(page, "홈에서 검색").fill("보건실")
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    with page.expect_event("requestfailed", predicate=lambda req: req.url == second):
        page.locator('.sidebar a[href="/community"]').first.click()
    pending[0].abort()
    expect(page.locator(".communitylist .postrow").first).to_be_visible()


run(home_and_search, exact_boundary, preview_then_search, growing_target,
    tail_after_preview_denied, preview_then_exit, preview_then_retry,
    expired_deep_page, duplicate_and_search, expired_search, tail_retry,
    update_same_card, tail_denied, cancel_search_on_exit)
