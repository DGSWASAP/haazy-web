"""Use login counts as a trigger only. A new server response must confirm the author and count."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, login, run

PATH = "/community/posts"
ME = 9223372036854775791


def visit(page, handlers, hint, positions, confirm, total=201):
    reads, pages = [], []
    rows = [
        {"id": i, "authorId": ME if i in positions else ME - 1, "title": f"소식 {i}", "content": "학교"}
        for i in range(1, total + 1)
    ]

    def profile(route):
        reads.append(1)
        initial = {**DEMO[PROFILE]["json"], "id": ME, "communityPostCount": hint}
        if len(reads) == 1:
            return route.fulfill(json=initial)
        if isinstance(confirm, int):
            return route.fulfill(status=confirm, json={})
        route.fulfill(json={**initial, **confirm})

    def posts(route):
        query = parse_qs(urlsplit(route.request.url).query)
        index = int(query["page"][0])
        assert query["size"] == ["100"]
        pages.append(index)
        route.fulfill(json=rows[index*100:(index+1)*100])

    handlers["GET", PROFILE] = profile
    handlers["GET", PATH] = posts
    login(page, "/me")
    page.get_by_role("link", name="내 게시글", exact=True).press("Enter")
    expect(page).to_have_url(BASE + "/me/posts")
    return reads, pages


def all_on_first(page, handlers):
    reads, pages = visit(page, handlers, 2, [1, 99], {})
    expect(page.locator(".postrow h3")).to_have_text(["소식 1", "소식 99"])
    assert len(reads) == 2 and pages == [0]


def no_posts(page, handlers):
    reads, pages = visit(page, handlers, 0, [], {})
    expect(page.get_by_text("아직 등록된 항목이 없어요.", exact=True)).to_be_visible()
    assert len(reads) == 2 and pages == [0]


def changed_count(page, handlers):
    reads, pages = visit(page, handlers, 1, [1, 111, 201], {"communityPostCount": 3})
    expect(page.locator(".postrow h3")).to_have_text(["소식 1", "소식 111", "소식 201"])
    assert len(reads) == 2 and pages == [0, 1, 2]


def stale_zero(page, handlers):
    reads, pages = visit(page, handlers, 0, [111], {"communityPostCount": 1})
    expect(page.locator(".postrow h3")).to_have_text(["소식 111"])
    assert len(reads) == 2 and pages == [0, 1, 2]


def missing_hint(page, handlers):
    reads, pages = visit(page, handlers, None, [100, 101], 403)
    expect(page.locator(".postrow h3")).to_have_text(["소식 100", "소식 101"])
    assert len(reads) == 1 and pages == [0, 1, 2]


def missing_confirmation(page, handlers):
    reads, pages = visit(page, handlers, 1, [1, 201], {"communityPostCount": None})
    expect(page.locator(".postrow h3")).to_have_text(["소식 1", "소식 201"])
    assert len(reads) == 2 and pages == [0, 1, 2]


def overestimated_hint(page, handlers):
    reads, pages = visit(page, handlers, 8, [1, 201], 403)
    expect(page.locator(".postrow h3")).to_have_text(["소식 1", "소식 201"])
    assert len(reads) == 1 and pages == [0, 1, 2]


def later_match(page, handlers):
    reads, pages = visit(page, handlers, 2, [1, 150], {}, 401)
    expect(page.locator(".postrow h3")).to_have_text(["소식 1", "소식 150"])
    assert len(reads) == 2 and pages == [0, 1]


def short_page(page, handlers):
    reads, pages = visit(page, handlers, 1, [99], 403, 99)
    expect(page.locator(".postrow h3")).to_have_text(["소식 99"])
    assert len(reads) == 1 and pages == [0]


def temporary_failure(page, handlers):
    reads, pages = visit(page, handlers, 1, [1, 201], 503)
    expect(page.locator(".postrow h3")).to_have_text(["소식 1", "소식 201"])
    assert len(reads) == 2 and pages == [0, 1, 2]


def wrong_user(page, handlers):
    reads, pages = visit(page, handlers, 1, [1], {"id": ME - 1})
    expect(page.locator("main [role=alert]")).to_contain_text("로그인 정보를 다시 확인해주세요.")
    expect(page.locator(".postrow")).to_have_count(0)
    assert len(reads) == 2 and pages == [0]


def denied(page, handlers):
    reads, pages = visit(page, handlers, 1, [1], 403)
    expect(button(page, "다시 시도")).to_be_visible()
    expect(page.locator(".postrow")).to_have_count(0)
    assert len(reads) == 2 and pages == [0]


run(all_on_first, no_posts, changed_count, stale_zero, missing_hint, short_page,
    temporary_failure, missing_confirmation, overestimated_hint, later_match, wrong_user, denied)
