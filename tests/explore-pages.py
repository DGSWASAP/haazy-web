"""A new first item may shift a previously seen errand onto the next API page."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import DEMO, button, login, run

ERRANDS = "/api/errands"
ITEM = DEMO[ERRANDS + "/1"]["json"]


def entry(number):
    return {**ITEM, "id": number, "title": f"합성 요청 {number}", "photos": [],
            "createdAt": f"2026-12-01T10:00:{number:02}Z"}


def open_list(page, handlers, load):
    requests = []

    def read(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        requests.append(index)
        rows, total = load(index)
        route.fulfill(json={"content": [entry(n) for n in rows], "number": index, "totalPages": total})

    handlers["GET", ERRANDS] = read
    handlers["GET", "/lost/items"] = lambda r: r.fulfill(json=[])
    login(page, "/explore")
    cards = page.locator(".boardtiles .offer")
    expect(cards).to_have_count(12)
    assert requests == [0]
    return cards, requests


def inserted(page, handlers):
    def load(index):
        # Two posts are added after the first page was read.
        if index == 0:
            return range(36, 24, -1), 3
        rows = list(range(38, 0, -1))
        return rows[index * 12:(index + 1) * 12], 4

    cards, requests = open_list(page, handlers, load)
    seen = []
    for current in range(3):
        if current:
            button(page, "다음").press("Enter")
        start = 36 - current * 12
        expect(cards.first.locator("h3")).to_have_text(f"합성 요청 {start}")
        expect(cards).to_have_count(12)
        seen += [card.get_attribute("href") for card in cards.all()]
    assert seen == [f"/errands/{n}" for n in range(36, 0, -1)]
    expect(button(page, "다음")).to_be_disabled()
    assert requests == [0, 1, 2, 3]


def repeated(page, handlers):
    repeat = True

    def load(index):
        if index == 0 or repeat:
            return range(24, 12, -1), 3
        return range(12, 0, -1), 2

    cards, requests = open_list(page, handlers, load)
    button(page, "다음").click()
    expect(page.locator("main [role=alert]")).to_contain_text("심부름")
    assert requests == [0, 1]
    repeat = False
    button(page, "다시 시도").click()
    expect(cards.first.locator("h3")).to_have_text("합성 요청 12")
    expect(button(page, "다음")).to_be_disabled()


run(inserted, repeated)
