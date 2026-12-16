"""Local board requests, page order, partial failures and search across the three layouts."""
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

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
        expect(page.get_by_role("heading", level=2)).to_contain_text(f"{i + 1}페이지에 {cards.count()}개")
        if i:
            expect(cards.first).to_be_focused()
            expect(cards.first).to_be_in_viewport()
    assert calls == [(i, "") for i in range(4)]
    button(page, "이전").press("Enter")
    expect(cards.first.locator("h3")).to_have_text("심부름 25")
    expect(cards.first).to_be_focused()
    expect(cards.first).to_be_in_viewport()
    field(page, "검색").fill("  ")
    expect(page.locator(".pager span")).to_have_text("3페이지")
    field(page, "검색").press_sequentially("abcde")
    expect(cards.first.locator("h3")).to_have_text("심부름 1")
    assert calls[4:] == [(0, "abcde")]
    button(page, "다음").press("Enter")
    expect(cards.first.locator("h3")).to_have_text("심부름 13")
    field(page, "검색").fill("abcde ")
    expect(page.locator(".pager span")).to_have_text("2페이지")
    assert calls[4:] == [(0, "abcde"), (1, "abcde")]


def local_filters(page, handlers):
    def posts(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        route.fulfill(json=[{"id": 6 if n else 20 + i, "title": "두 번째" if n else "첫 번째", "content": "본문"}
                            for i in range(1 if n else 12)])

    handlers["GET", COMMUNITY] = posts
    login(page, "/community")
    button(page, "다음").click()
    expect(page.locator(".postrow h3")).to_have_text("두 번째")
    expect(page.locator(".postrow")).to_be_focused()
    field(page, "검색").fill("  두 번째 ")
    expect(page.locator(".pager span")).to_have_text("2페이지")
    expect(page.get_by_role("heading", level=2)).to_have_text("검색 결과 · 2페이지에 1개")
    expect(page.locator(".postrow")).to_have_count(1)
    photo, other = DEMO[COMMUNITY + "/6"]["json"]["imageUrls"]
    requests = []
    page.on("request", lambda request: requests.append(urlsplit(request.url).path))
    handlers["GET", photo] = lambda r: r.fulfill(status=503, json={})
    page.locator(".postrow").click()
    expect(page.locator(".gallery img")).to_have_count(1)
    retry = page.get_by_role("button", name=re.compile("사진 1 다시 불러오기"))
    # A partial download may still have a successful status and JPEG content type.
    partial = (ROOT / "demo/media" / DEMO[photo]["media"]).read_bytes()[:20]
    handlers["GET", photo] = lambda r: r.fulfill(content_type="image/jpeg", body=partial)
    with page.expect_response(BASE + photo):
        retry.click()
    expect(retry).to_be_visible()
    del handlers["GET", photo]
    retry.press("Enter")
    images = page.locator(".gallery img")
    expect(images).to_have_count(2)
    for image in images.all():
        expect(image).to_have_js_property("complete", True)
        assert image.evaluate("img => img.naturalWidth") > 0
    assert requests.count(photo) == 3 and requests.count(other) == 1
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
    search = field(page, "검색")
    expect(search).to_be_visible()
    page.evaluate("document.fonts.ready")
    assert search.evaluate("""el => {
        const ctx = document.createElement("canvas").getContext("2d");
        ctx.font = getComputedStyle(el, "::placeholder").font;
        return ctx.measureText(el.placeholder).width <= el.clientWidth;
    }""")
    search.fill(" abc ")
    expect(page.locator(".foundcard")).to_have_count(1)
    field(page, "분실·습득 유형").select_option("FOUND" if ITEM["type"] == "LOST" else "LOST")
    expect(page.get_by_text("검색 결과가 없어요.")).to_be_visible()
    field(page, "분실·습득 유형").select_option("")
    expect(page.locator(".foundcard")).to_have_count(1)
    assert len(reads) == 1


def photo_keyboard(page, handlers):
    width = page.viewport_size["width"]
    if width != 320:
        page.set_viewport_size({"width": 768 if width == 390 else 1024, "height": 390})
    login(page, "/community")
    page.locator('main a[href="/community/6"]').click()
    photos = page.locator(".gallery").get_by_role("button", name=re.compile("사진 [12] 크게 보기"))
    expect(photos).to_have_count(2)
    page.wait_for_function("() => [...document.querySelectorAll('.gallery img')].every(x => x.naturalWidth)")
    photos.last.focus()
    for key, photo in [("Shift+Tab", photos.first), ("Tab", photos.last)]:
        page.keyboard.press(key)
        expect(photo).to_be_focused()
        assert photo.evaluate("""el => {
            const r = el.getBoundingClientRect();
            const dock = document.querySelector('.dock').getBoundingClientRect();
            const bottom = dock.height ? dock.top : innerHeight;
            return el.matches(':focus-visible') && el.getClientRects().length === 1 &&
                r.top >= 6 && r.bottom <= bottom - 6;
        }""")
    scroll = page.evaluate("scrollY")
    src = photos.last.locator("img").get_attribute("src")
    page.keyboard.press("Enter")
    viewer = page.get_by_role("dialog")
    expect(viewer.locator("img")).to_have_attribute("src", src)
    expect(viewer.locator("img")).to_be_in_viewport(ratio=1)
    assert len(page.context.pages) == 1
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(photos.last).to_be_focused()
    assert abs(page.evaluate("scrollY") - scroll) <= 1
    first = photos.first.locator("img")
    first.click()
    expect(viewer.locator("img")).to_have_attribute("src", first.get_attribute("src"))
    viewer.click(position={"x": 5, "y": 5})
    expect(viewer).to_have_count(0)
    expect(photos.first).to_be_focused()


def photo_space(page, handlers):
    photo = "/api/errands/6/photos/1"
    pending = []
    handlers["GET", photo] = pending.append
    with page.expect_request(BASE + photo):
        login(page, "/explore")
    card = page.locator('.boardtiles a[href="/errands/6"]')
    expect(card.locator(".photohint")).to_be_visible()
    image = card.locator(".offerimg")
    badge = card.locator(".availability")
    title = card.locator("h3")
    before = [el.bounding_box() for el in (image, badge, title)]
    record = DEMO[photo]
    pending.pop().fulfill(path=ROOT / "demo/media" / record["media"], content_type=record["type"])
    expect(card.locator("img")).to_be_visible()
    assert [el.bounding_box() for el in (image, badge, title)] == before
    no_photo = page.locator(".boardtiles .foundcard .offerimg").first
    assert no_photo.bounding_box()["height"] < image.bounding_box()["height"]


def long_cards(page, handlers):
    title = "체육대회 준비물 미술실로 옮기기 " * 5 + "마지막 조"
    location = "신관 도서관 2층 북쪽 계단 앞 사물함 " * 10 + "오른쪽"
    errand = {**ERRAND, "title": title, "price": 2147483647, "content": f"\u2063장소: {location}\n\n준비 물품"}
    found = {**ITEM, "title": title, "location": location}
    handlers["GET", ERRANDS] = lambda r: r.fulfill(json={"content": [errand], "number": 0, "totalPages": 1})
    handlers["GET", LOST] = lambda r: r.fulfill(json=[found])
    handlers["GET", f"{LOST}/{found['id']}"] = lambda r: r.fulfill(json=found)
    login(page, "/login")
    for selector in (".showcase .offer", ".offerlist .offer", ".boardtiles .foundcard"):
        if selector.startswith(".boardtiles"):
            page.goto(BASE + "/lost")
        card = page.locator(selector)
        expect(card.get_by_role("heading", name=title, exact=True)).to_be_visible()
        if card.locator(".amount").count():
            assert card.locator(".amount").evaluate("""el => {
                const r = document.createRange();
                r.selectNodeContents(el);
                return r.getBoundingClientRect().height < 2 * parseFloat(getComputedStyle(el).fontSize)
                    && el.scrollWidth <= el.clientWidth;
            }""")
        assert card.locator("h3").evaluate(
            "el => el.clientHeight <= parseFloat(getComputedStyle(el).lineHeight) * 3 + 1"
        )
        if card.locator(".offerloc").is_visible():
            expect(card).to_have_accessible_name(re.compile("사물함 오른쪽"))
            assert card.locator(".offerloc").evaluate(
                "el => el.clientHeight <= parseFloat(getComputedStyle(el).lineHeight) * 2 + 1"
            )
    card.press("Enter")
    expect(page.locator("main h1")).to_have_text(title)
    expect(page.locator("article")).to_contain_text(location)
    assert page.locator("main h1").evaluate("el => getComputedStyle(el).overflowY === 'visible'")


def explore_progress(page, handlers):
    pending = {ERRANDS: [], LOST: []}
    for path in pending:
        handlers["GET", path] = pending[path].append
    with page.expect_request(BASE + ERRANDS + "?*"), page.expect_request(BASE + LOST + "?*"):
        login(page, "/explore")
    status = page.locator("main .state[role=status]")
    expect(status).to_have_count(1)
    expect(status).to_contain_text("심부름과 분실물")
    pending[ERRANDS].pop().fulfill(status=503, json={})
    expect(status).to_contain_text("분실물")
    expect(status).not_to_contain_text("심부름")
    pending[LOST].pop().fulfill(status=503, json={})
    expect(status).to_have_count(0)
    retries = button(page, "다시 시도")
    expect(retries).to_have_count(2)
    expect(retries.first).to_have_accessible_description(re.compile("심부름"))
    expect(retries.last).to_have_accessible_description(re.compile("분실물"))
    del handlers["GET", ERRANDS]
    retries.first.press("Enter")
    expect(page.locator(".boardtiles .offer").first).to_be_visible()
    expect(retries).to_have_count(1)
    expect(retries).to_have_accessible_description(re.compile("분실물"))
    del handlers["GET", LOST]
    retries.click()
    expect(page.locator(".foundcard").first).to_be_visible()
    expect(retries).to_have_count(0)


def partial_failure(page, handlers):
    handlers["GET", LOST] = lambda r: r.fulfill(status=503, json={})
    login(page, "/explore")
    expect(page.locator(".boardtiles .offer").first).to_be_visible()
    expect(page.locator("main [role=alert]")).to_contain_text("분실물")
    del handlers["GET", LOST]
    button(page, "다시 시도").click()
    expect(page.locator(".foundcard").first).to_be_visible()
    expect(page.locator("main [role=alert]")).to_have_count(0)


def repeated_lost_page(page, handlers):
    calls = []
    rows = [{**ITEM, "id": i + 1, "photos": []} for i in range(100)]

    def read(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        calls.append(n)
        # End the fixture even if the client fails to stop on the repeated batch.
        route.fulfill(json=rows if n < 2 else [])

    handlers["GET", LOST] = read
    login(page, "/lost")
    expect(page.locator("main [role=alert]")).to_contain_text("분실물 목록")
    assert calls == [0, 1]
    rows.pop()
    button(page, "다시 시도").press("Enter")
    expect(page.locator(".foundcard")).to_have_count(99)
    assert calls == [0, 1, 0]


def lost_actions(page, handlers):
    path = LOST + "/3"
    pending = []
    handlers["DELETE", path] = handlers["PATCH", path + "/complete"] = pending.append
    login(page, "/lost/3")
    page.on("dialog", lambda d: d.accept())
    remove = button(page, "삭제")
    complete = button(page, "완료 처리")
    edit = page.get_by_role("link", name="수정", exact=True)
    with page.expect_request(lambda r: r.method == "DELETE"):
        remove.press("Enter")
    expect(complete).to_be_disabled()
    expect(edit).to_have_count(0)
    pending.pop().fulfill(status=503, json={})
    expect(complete).to_be_enabled()
    expect(edit).to_be_visible()
    with page.expect_request(BASE + path + "/complete"):
        complete.click()
    expect(remove).to_be_disabled()
    expect(edit).to_have_count(0)
    item = {**DEMO[path]["json"], "status": "COMPLETED"}
    handlers["GET", path] = lambda r: r.fulfill(json=item)
    pending.pop().fulfill(json=item)
    expect(page.locator(".article .tag")).to_have_text("찾았어요")
    expect(remove).to_have_count(0)


run(pages, local_filters, photo_keyboard, photo_space, long_cards, explore_progress, partial_failure, repeated_lost_page, lost_actions)
