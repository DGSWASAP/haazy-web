"""Check the authenticated photo GET, not just the native img loading attribute."""
from collections import Counter

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, login, run

PHOTO = DEMO["/api/errands/6/photos/1"]
MEDIA = ROOT / "demo/media" / PHOTO["media"]
COUNT = 12


def fixture(page, handlers, path):
    calls = Counter()
    rows = []
    posts = path in ("/community", "/me/posts")
    api = "/community/posts" if posts else "/lost/items" if path == "/lost" else "/api/errands"

    def photo(route):
        assert route.request.headers.get("authorization", "").startswith("Bearer ")
        calls[route.request.url] += 1
        route.fulfill(path=MEDIA, content_type=PHOTO["type"])

    for i in range(COUNT):
        url = f"{api}/{i + 1}/photos/1"
        row = dict(id=i + 1, title=f"사진 {i + 1}", content="내용", categoryId=1,
                   createdAt=f"2026-12-{COUNT - i:02d}T10:00:00")
        if posts:
            row.update(authorId=DEMO["/api/users/me"]["json"]["id"], authorNickname="학생", imageUrls=[url])
        else:
            row.update(photos=[dict(id=1, url=url)])
            if path == "/lost":
                row.update(type="LOST" if i == COUNT - 1 else "FOUND", location="학교", status="SEARCHING")
            else:
                row.update(requesterId=29, status="MATCHING", price=100)
        rows.append(row)
        handlers["GET", url] = photo

    data = dict(content=rows, number=0, totalPages=1) if api == "/api/errands" else rows
    handlers["GET", api] = lambda r: r.fulfill(json=data)
    if path == "/explore":
        handlers["GET", "/lost/items"] = lambda r: r.fulfill(json=[])
    login(page, path)
    cards = page.locator("main .postrow" if posts else ".boardtiles .offer")
    expect(cards).to_have_count(COUNT)
    return cards, calls


def boxes(cards):
    return cards.evaluate_all("""items => items.map(item => {
        const r = item.querySelector('.offerimg,.postthumb').getBoundingClientRect();
        return [r.top, r.bottom, r.width, r.height];
    })""")


def check(page, handlers, path):
    # The login button can leave the pointer over a desktop card, which
    # intentionally translates by 2px on hover. Compare layout at rest.
    page.emulate_media(reduced_motion="reduce")
    cards, calls = fixture(page, handlers, path)
    page.mouse.move(0, 0)
    page.evaluate("() => document.fonts.ready")
    before = boxes(cards)
    height = page.viewport_size["height"]
    near = sum(top < height + 120 and bottom > -120 for top, bottom, *_ in before)
    if height < 900:
        assert 0 < near < COUNT, before
    photos = cards.locator('img[src^="blob:"]')
    expect(photos).to_have_count(near)
    assert len(calls) == near
    assert before == boxes(cards), (before, boxes(cards), page.evaluate("scrollY"))

    # Do not scroll. Keyboard focus alone must reveal a distant thumbnail.
    cards.last.evaluate("el => el.focus({preventScroll: true})")
    expect(cards.last).to_be_focused()
    expect(cards.last.locator('img[src^="blob:"]')).to_have_count(1)
    assert page.evaluate("scrollY") == 0
    assert len(calls) == min(near + 1, COUNT)

    cards.last.scroll_into_view_if_needed()
    for card in reversed(cards.all()):
        card.scroll_into_view_if_needed()
        expect(card.locator('img[src^="blob:"]')).to_have_count(1)
    assert len(calls) == COUNT and set(calls.values()) == {1}
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_function("scrollY === 0")
    assert before == boxes(cards), (before, boxes(cards), page.evaluate("scrollY"))


def errands(page, handlers):
    check(page, handlers, "/errands")


def lost(page, handlers):
    check(page, handlers, "/lost")


def explore(page, handlers):
    check(page, handlers, "/explore")


def community(page, handlers):
    check(page, handlers, "/community")


def my_posts(page, handlers):
    check(page, handlers, "/me/posts")


def filter_while_loading(page, handlers):
    # Only the final row matches. Moving it on screen must also reveal its
    # picture when the same keyed component is reused after filtering.
    page.set_viewport_size({"width": page.viewport_size["width"], "height": 480})
    cards, calls = fixture(page, handlers, "/lost")
    path = f"/lost/items/{COUNT}/photos/1"
    pending = []
    assert not calls[BASE + path]
    handlers["GET", path] = lambda r: pending.append(r)
    select = page.get_by_label("분실·습득 유형")
    with page.expect_request(BASE + path):
        select.select_option("LOST")
    expect(cards).to_have_count(1)
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + path):
        select.select_option("FOUND")
    pending[0].abort()
    expect(cards).to_have_count(COUNT - 1)
    expect(page.locator(f'.boardtiles [href="/lost/{COUNT}"]')).to_have_count(0)


def without_observer(page, handlers):
    page.add_init_script("window.IntersectionObserver = undefined")
    cards, calls = fixture(page, handlers, "/community")
    expect(cards.locator('img[src^="blob:"]')).to_have_count(COUNT)
    assert len(calls) == COUNT and set(calls.values()) == {1}


run(errands, lost, explore, community, my_posts, filter_while_loading, without_observer)
