"""Chat photo requests and the scroll anchor, using local authenticated fixtures."""
from pathlib import Path

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
FIRST, LAST = 101, 112
PHOTO = DEMO["/community/posts/6/photos/6"]
MEDIA = ROOT / "demo/media" / Path(PHOTO["media"]).name


def url(number):
    return f"{MESSAGES}/{number}/photo"


def start(page, handlers, dimensions=None):
    pending, rows = [], []
    handlers["PUT", ROOM + "/read"] = lambda route: route.fulfill(status=204)
    for n in range(FIRST, LAST + 1):
        size = {"width": 688, "height": 860} if dimensions is None else dimensions
        rows.append({
            **DEMO[MESSAGES]["json"][-1], "id": n, "kind": "PHOTO", "content": None,
            "photo": {"url": url(n), **size},
        })
        handlers["GET", url(n)] = pending.append
    handlers["GET", MESSAGES] = lambda route: route.fulfill(json=rows)
    with page.expect_request(BASE + url(LAST)):
        login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    return pending


def settle(page):
    page.evaluate("""async () => {
        await document.fonts.ready;
        await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
    }""")


def serve(route):
    route.fulfill(path=MEDIA, content_type=PHOTO["type"])


def finish(page, pending):
    count = page.locator(".bubble img[src]").count() + len(pending)
    arrivals = pending.copy()
    pending.clear()
    for request in arrivals:
        serve(request)
    page.wait_for_function("""count => {
        const images = Array.from(document.querySelectorAll('.bubble img[src]'));
        return images.length === count && images.every(img => img.naturalHeight);
    }""", arg=count)
    settle(page)


def geometry(page):
    return page.locator(".messages").evaluate("""el => {
        const boxes = Array.from(el.querySelectorAll('.bubble'), n => {
            const { x, y, width, height } = n.getBoundingClientRect();
            return [x, y, width, height];
        });
        return [el.scrollTop, el.scrollHeight - el.clientHeight, boxes];
    }""")


def visible_only(page, handlers):
    pending = start(page, handlers)
    settle(page)
    before = geometry(page)
    assert abs(before[0] - before[1]) <= 1
    assert 0 < len(pending) < LAST - FIRST + 1
    assert all(r.request.url != BASE + url(FIRST) for r in pending)
    finish(page, pending)
    expect(page.locator(".bubble img[src]").last).to_be_in_viewport()
    assert not pending and geometry(page) == before
    with page.expect_request(BASE + url(FIRST)):
        page.locator(".messages").evaluate("el => el.scrollTop = 0")
    settle(page)
    top = geometry(page)
    finish(page, pending)
    expect(page.locator(f"#message-{FIRST} img")).to_be_in_viewport()
    assert not pending and geometry(page) == top


def keyboard_preview(page, handlers):
    pending = start(page, handlers)
    settle(page)
    finish(page, pending)
    first = page.locator(f"#message-{FIRST} .photo-open")
    expect(first).not_to_be_in_viewport()
    with page.expect_request(BASE + url(FIRST)):
        first.evaluate("el => el.focus({preventScroll:true})")
    expect(first).to_be_focused()
    finish(page, pending)
    expect(first).to_have_accessible_name("채팅 사진 크게 보기")
    expect(first).to_be_focused()
    for n in range(FIRST, LAST + 1):
        handlers["GET", url(n)] = serve
    first.press("Enter")
    expect(page.get_by_role("dialog", name="채팅 사진 크게 보기")).to_be_visible()
    page.keyboard.press("Escape")
    expect(first).to_be_focused()
    save = page.locator(f"#message-{FIRST} a[download]")
    expect(save).to_have_attribute("href", first.locator("img").get_attribute("src"))


def cancel_and_retry(page, handlers):
    pending = start(page, handlers)
    query = field(page, "대화 내용 검색")
    last = BASE + url(LAST)
    with page.expect_event("requestfailed", predicate=lambda req: req.url == last):
        query.fill("일치하는 내용이 없는 검색")
    expect(page.locator(".bubble")).to_have_count(0)
    for route in pending:
        route.abort()
    for n in range(FIRST, LAST):
        handlers["GET", url(n)] = serve
    handlers["GET", url(LAST)] = lambda route: route.fulfill(status=503, json={})
    with page.expect_request(last):
        query.clear()
    retry = button(page, "채팅 사진 다시 불러오기")
    expect(retry).to_be_visible()
    handlers["GET", url(LAST)] = serve
    with page.expect_request(last):
        retry.click()
    expect(page.locator(f"#message-{LAST} img[src]")).to_be_visible()
    settle(page)


def eager_fallback(page, handlers):
    page.add_init_script("window.IntersectionObserver = undefined")
    pending = start(page, handlers)
    settle(page)
    assert len(pending) == LAST - FIRST + 1
    finish(page, pending)
    expect(page.locator(".bubble img")).to_have_count(LAST - FIRST + 1)


def mismatched_size(page, handlers):
    pending = start(page, handlers, dimensions={"width": 2, "height": 2})
    settle(page)
    for n in range(FIRST, LAST + 1):
        handlers["GET", url(n)] = serve
    for request in pending:
        serve(request)
    page.wait_for_function("""() => {
        const img = document.querySelector('#message-112 img');
        return img?.naturalWidth === 688 && img.clientWidth > 100 && img.clientHeight > img.clientWidth;
    }""")


def unknown_size(page, handlers):
    pending = start(page, handlers, dimensions={"width": 0, "height": 860})
    settle(page)
    assert len(pending) == LAST - FIRST + 1
    finish(page, pending)
    expect(page.locator(".bubble img")).to_have_count(LAST - FIRST + 1)


run(visible_only, keyboard_preview, cancel_and_retry, eager_fallback, mismatched_size, unknown_size)
