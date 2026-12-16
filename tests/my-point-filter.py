"""Read-only filters on an existing page of synthetic transactions."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run

PATH = "/api/points/me/transactions"
EARN = "적립 (+)"
SPEND = "사용 (-)"


def item(i, amount):
    return dict(id=i, description=f"거래 {i}", amount=amount, createdAt="2026-12-12T10:10:00Z")


def choose(page, label):
    chip = button(page, label)
    chip.press("Enter")
    expect(chip).to_be_focused()
    expect(chip).to_have_attribute("aria-pressed", "true")
    group = page.get_by_role("group", name="현재 페이지 거래 유형")
    expect(group.locator("[aria-pressed=true]")).to_have_count(1)


def filter_existing(page, handlers):
    reads = []

    def respond(route):
        reads.append(parse_qs(urlsplit(route.request.url).query))
        route.fulfill(json={"content": [item(1, 10), item(2, -20), item(3, 1200)], "totalPages": 1, "number": 0})

    handlers["GET", PATH] = respond
    login(page, "/me")
    page.get_by_role("link", name="내 포인트", exact=True).press("Enter")
    rows = page.locator("main .panel > .row")
    expect(rows).to_have_count(3)
    stats = page.locator(".stats").inner_text()
    page.get_by_text("포인트 충전 체험", exact=True).click()
    field(page, "체험 포인트").fill("17")
    choose(page, EARN)
    expect(rows.locator("strong")).to_have_text(["거래 1", "거래 3"])
    expect(rows.locator(".rowend")).to_have_text(["+10 P", "+1,200 P"])
    expect(page.get_by_text("현재 페이지 기준 · 2건")).to_be_visible()
    choose(page, SPEND)
    expect(rows.locator("strong")).to_have_text(["거래 2"])
    expect(rows.locator(".rowend")).to_have_text(["-20 P"])
    choose(page, "전체")
    expect(rows).to_have_count(3)
    expect(field(page, "체험 포인트")).to_have_value("17")
    assert page.locator(".stats").inner_text() == stats
    assert reads == [{"page": ["0"], "size": ["20"]}]


def empty_page_and_back(page, handlers):
    pages = []

    def respond(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        pages.append(n)
        rows = [item(n + 1, 10 if n == 1 else -10)]
        route.fulfill(json={"content": rows, "number": n, "totalPages": 3})

    handlers["GET", PATH] = respond
    login(page, "/me/points")
    choose(page, SPEND)
    first = page.locator("main .panel > .row").first
    expect(first.locator("strong")).to_have_text("거래 1")
    button(page, "다음").press("Enter")
    empty = page.get_by_text("현재 페이지에 이 유형의 거래가 없어요.")
    expect(empty).to_be_focused()
    expect(button(page, "다음")).to_be_enabled()
    button(page, "다음").press("Enter")
    expect(first).to_be_focused()
    expect(first.locator("strong")).to_have_text("거래 3")
    expect(button(page, "다음")).to_be_disabled()
    button(page, "이전").press("Enter")
    expect(empty).to_be_focused()
    choose(page, EARN)
    expect(first.locator("strong")).to_have_text("거래 2")
    assert pages == [0, 1, 2, 1]
    page.locator("main a.back").press("Enter")
    expect(page).to_have_url(BASE + "/me")
    page.go_back()
    expect(button(page, EARN)).to_have_attribute("aria-pressed", "true")
    expect(first.locator("strong")).to_have_text("거래 2")
    assert pages == [0, 1, 2, 1, 1]


def retry_and_empty_history(page, handlers):
    handlers["GET", PATH] = lambda r: r.fulfill(status=503, json={})
    login(page, "/me/points")
    expect(page.get_by_role("alert")).to_be_visible()
    choose(page, SPEND)
    handlers["GET", PATH] = lambda r: r.fulfill(json=[])
    button(page, "다시 시도").press("Enter")
    expect(page.get_by_text("현재 페이지에 이 유형의 거래가 없어요.")).to_be_visible()
    choose(page, "전체")
    expect(page.get_by_text("거래 내역이 없습니다.")).to_be_visible()
    expect(button(page, "다음")).to_have_count(0)


def change_filter_during_load(page, handlers):
    pending = []
    handlers["GET", PATH] = pending.append
    with page.expect_request(BASE + PATH + "*"):
        login(page, "/me/points")
    choose(page, EARN)
    choose(page, SPEND)
    assert len(pending) == 1
    pending.pop().fulfill(json=[item(1, -10), item(2, 10)])
    expect(page.locator("main .panel > .row strong")).to_have_text(["거래 1"])


run(filter_existing, empty_page_and_back, retry_and_empty_history, change_filter_during_load)
