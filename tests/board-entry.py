"""Verify board chunks and detail requests together, including failed or abandoned loads."""
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, login, run

ARTICLE = re.compile(r"/assets/boards-[^/]+\.js$")
LIST = re.compile(r"/assets/boardList-[^/]+\.js$")
POST = "/community/posts/6"
PATH = "/community/6"


def open_list(page):
    scripts = []
    page.on("request", lambda req: scripts.append(req.url) if req.resource_type == "script" else None)
    login(page, "/community")
    link = page.locator(f'.communitylist a[href="{PATH}"]')
    expect(link).to_be_visible()
    assert sum(bool(LIST.search(url)) for url in scripts) == 1
    assert not any(re.search(r"/(boards|workflow|chatApi|chatNames|chatDirectory|photos)-", url) for url in scripts)
    return link


def parallel_read(page, handlers):
    pending, reads = [], []
    link = open_list(page)
    page.route(ARTICLE, lambda r: pending.append(r))

    def respond(route):
        reads.append(route.request.method)
        route.fulfill(json=DEMO[POST]["json"])

    handlers["GET", POST] = respond
    link.focus()
    with page.expect_response(BASE + POST), page.expect_request(ARTICLE):
        page.keyboard.press("Enter")
    expect(page.locator("main [role=status]")).to_have_text("불러오는 중…")
    pending[0].fallback()
    expect(page.locator("article.article")).to_be_visible()
    assert reads == ["GET"]


def back_during_load(page, handlers):
    chunks, reads = [], []
    link = open_list(page)
    page.route(ARTICLE, lambda r: chunks.append(r))
    handlers["GET", POST] = lambda r: reads.append(r)
    with page.expect_request(BASE + POST), page.expect_request(ARTICLE):
        link.click()
    with page.expect_event("requestfailed", predicate=lambda r: r.url == BASE + POST):
        page.go_back()
    expect(link).to_be_visible()
    chunks[0].fallback()
    reads[0].abort()
    handlers["GET", POST] = lambda r: r.fulfill(status=503, json={"message": "합성 오류"})
    page.go_forward()
    expect(page.locator("main [role=alert]")).to_be_visible()
    handlers.pop(("GET", POST))
    button(page, "다시 시도").click()
    expect(page.locator("article.article")).to_be_visible()
    expect(page).to_have_url(BASE + PATH)


def missing_code(page, handlers):
    pending = []
    link = open_list(page)
    page.route(ARTICLE, lambda r: pending.append(r))
    with page.expect_response(BASE + POST), page.expect_request(ARTICLE):
        link.click()
    pending[0].fulfill(status=404, body="missing")
    expect(page.locator("main [role=alert]")).to_contain_text("화면을 불러오지 못했습니다.")
    page.unroute(ARTICLE)
    button(page, "페이지 새로고침").click()
    expect(page.locator("article.article")).to_be_visible()


def direct_editor(page, handlers):
    calls = []
    page.on("request", lambda req: calls.append(urlsplit(req.url).path))
    login(page, "/lost/new")
    expect(page.get_by_role("heading", name="분실물 글쓰기")).to_be_visible()
    assert not any(LIST.search(path) or path == "/lost/items/new" for path in calls)
    assert any(ARTICLE.search(path) for path in calls)


run(parallel_read, back_during_load, missing_code, direct_editor)
