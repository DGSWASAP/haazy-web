"""Clear the focused search field without submitting, resetting filters or losing a draft."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run


def search_bounds(query):
    return query.evaluate("""el => {
        const {left, top, width, height} = el.closest('.search').getBoundingClientRect();
        return [left, top, width, height];
    }""")


def local_filter(page, handlers):
    path = "/lost/items"
    item = DEMO[path + "?page=0&size=100"]["json"][0]
    rows = [{**item, "id": i, "title": f"물건 {i}", "photos": [], "type": kind}
            for i, kind in enumerate(["FOUND", "LOST", "LOST"], start=1)]
    handlers["GET", path] = lambda r: r.fulfill(json=rows)
    login(page, "/lost")
    cards = page.locator(".foundcard")
    expect(cards).to_have_count(3)
    field(page, "분실·습득 유형").select_option("LOST")
    search = field(page, "검색")
    clear = button(page, "검색어 지우기")
    expect(clear).to_have_count(0)
    before = search_bounds(search)
    search.fill("물건 3")
    expect(cards).to_have_count(1)
    expect(clear).to_be_visible()
    assert search_bounds(search) == before
    rect = clear.bounding_box()
    assert rect["width"] >= 36 and rect["height"] >= 36
    assert search.bounding_box()["width"] > 48
    if page.viewport_size["width"] < 700:
        clear.tap()
    else:
        search.press("Tab")
        expect(clear).to_be_focused()
        clear.press("Enter")
    expect(search).to_be_focused()
    expect(search).to_have_value("")
    expect(clear).to_have_count(0)
    expect(cards).to_have_count(2)
    expect(field(page, "분실·습득 유형")).to_have_value("LOST")
    assert search_bounds(search) == before


def home(page, handlers):
    login(page, "/login")
    query = field(page, "홈에서 검색")
    expect(query).to_be_visible()
    page.evaluate("document.fonts.ready")
    before = search_bounds(query)
    query.fill("학교")
    clear = button(page, "홈에서 검색 지우기")
    expect(clear).to_be_in_viewport()
    assert search_bounds(query) == before
    assert query.evaluate("""el => {
        const box = el.closest('.search');
        return getComputedStyle(box).outlineStyle !== 'none' &&
            box.querySelector('button').offsetHeight <= box.offsetHeight;
    }""")
    clear.press("Enter")
    expect(query).to_have_value("")
    expect(query).to_be_focused()


def ime_and_draft(page, handlers):
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(3)
    draft = field(page, "메시지")
    draft.fill("작성하던 메시지")
    query = field(page, "대화 내용 검색")
    query.fill("합성 검색")
    query.dispatch_event("compositionstart")
    query.press("Escape")
    expect(query).to_have_value("합성 검색")
    query.dispatch_event("compositionend")
    query.press("Escape")
    expect(query).to_be_focused()
    expect(query).to_have_value("")
    expect(page.locator(".bubble")).to_have_count(3)
    expect(draft).to_have_value("작성하던 메시지")
    query.fill("   ")
    button(page, "대화 내용 검색 지우기").click()
    expect(query).to_have_value("")
    expect(query).to_be_focused()
    expect(draft).to_have_value("작성하던 메시지")


def cancel_candidate(page, handlers):
    pending = []
    path = "/api/chat/rooms/candidates"
    handlers["GET", path] = pending.append
    login(page, "/chats/new")
    query = field(page, "회원 이름")
    query.fill("동명")
    with page.expect_request(BASE + path + "*"):
        button(page, "회원 검색").press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: urlsplit(req.url).path == path):
        button(page, "회원 이름 지우기").press("Enter")
    assert len(pending) == 1
    pending.pop().abort()
    expect(query).to_be_focused()
    expect(query).to_have_value("")
    expect(button(page, "회원 검색")).to_be_disabled()
    expect(page.locator(".candidate")).to_have_count(0)


def cancel_board(page, handlers):
    pending = []
    path = "/api/errands"
    item = DEMO[path + "?page=0&size=12"]["json"]["content"][0]

    def list_page(route):
        query = parse_qs(urlsplit(route.request.url).query)
        if query.get("keyword"):
            pending.append(route)
        else:
            route.fulfill(json={"content": [{**item, "photos": []}], "number": 0, "totalPages": 1})

    handlers["GET", path] = list_page
    login(page, "/errands")
    expect(page.locator(".offer h3")).to_have_text(item["title"])
    query = field(page, "검색")
    with page.expect_request(BASE + path + "*"):
        query.fill("학교")
    with page.expect_event("requestfailed", predicate=lambda req: urlsplit(req.url).path == path):
        query.press("Escape")
    assert len(pending) == 1
    pending.pop().abort()
    expect(page.locator(".offer h3")).to_have_text(item["title"])
    expect(query).to_have_value("")
    expect(query).to_be_focused()


run(local_filter, home, ime_and_draft, cancel_candidate, cancel_board)
