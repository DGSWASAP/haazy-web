"""Filter only the signed-in author's posts, including those after the first API page."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, login, run

PATH = "/community/posts"
ME = DEMO[PROFILE]["json"]["id"]


def post(i, category, owner=ME):
    return {"id": i, "title": f"내 글 {i}", "content": "본문", "authorId": owner,
            "categoryName": category, "categoryId": 4}


def choose(page, name):
    chip = button(page, name)
    chip.press("Enter")
    expect(chip).to_have_attribute("aria-pressed", "true")
    expect(chip).to_be_focused()
    expect(page.locator(".post-categories [aria-pressed=true]")).to_have_count(1)


def categories_across_pages(page, handlers):
    calls = []

    def respond(route):
        query = parse_qs(urlsplit(route.request.url).query)
        calls.append(query)
        rows = ([post(1, "모집"), post(2, "정보"), post(3, "모집", str(ME))]
                + [post(i, "다른 회원의 분류", ME + 1) for i in range(4, 101)])
        route.fulfill(json=rows if query["page"] == ["0"] else [post(101, "소식")])

    handlers["GET", PATH] = respond
    login(page, "/me")
    page.get_by_role("link", name="내 게시글", exact=True).press("Enter")
    groups = page.get_by_role("group", name="내 게시글 카테고리")
    expect(groups.get_by_role("button")).to_have_text(["전체", "모집", "정보", "소식"])
    rows = page.locator(".postrow h3")
    expect(rows).to_have_text(["내 글 1", "내 글 2", "내 글 3", "내 글 101"])
    choose(page, "모집")
    expect(rows).to_have_text(["내 글 1", "내 글 3"])
    expect(page.get_by_role("heading", level=2)).to_have_text("작성한 게시글 2개")
    choose(page, "소식")
    expect(rows).to_have_text(["내 글 101"])
    choose(page, "전체")
    expect(rows).to_have_count(4)
    assert calls == [{"page": [str(n)], "size": ["100"]} for n in range(2)]
    assert "소식" not in page.evaluate("JSON.stringify(history.state)")


def return_from_detail(page, handlers):
    rows = [post(6, "학교 행사"), post(5, "동아리"), post(8, "공지")]
    handlers["GET", PATH] = lambda r: r.fulfill(json=rows)
    login(page, "/me/posts")
    choose(page, "학교 행사")
    page.locator(".postrow").first.click()
    expect(page).to_have_url(BASE + "/community/6")
    page.locator("main a.back").press("Enter")
    expect(page.locator(".postrow h3")).to_have_text(["내 글 6"])
    expect(button(page, "학교 행사")).to_have_attribute("aria-pressed", "true")
    page.locator(".postrow").first.click()
    expect(page).to_have_url(BASE + "/community/6")
    rows.pop(0)
    page.go_back()
    expect(button(page, "전체")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".postrow h3")).to_have_text(["내 글 5", "내 글 8"])
    # Restoring a removed category on the server must not restore an abandoned filter.
    page.locator(".postrow").first.click()
    expect(page).to_have_url(BASE + "/community/5")
    rows.append(post(9, "학교 행사"))
    page.go_back()
    expect(button(page, "전체")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".postrow h3")).to_have_text(["내 글 5", "내 글 8", "내 글 9"])


def long_or_reserved_label(page, handlers):
    long_name = "A" * 120
    handlers["GET", PATH] = lambda r: r.fulfill(json=[post(6, "전체"), post(7, long_name)])
    login(page, "/me/posts")
    choose(page, "전체 (카테고리)")
    expect(page.locator(".postrow h3")).to_have_text(["내 글 6"])
    choose(page, long_name)
    expect(page.locator(".postrow h3")).to_have_text(["내 글 7"])


def single_or_empty(page, handlers):
    rows = [post(6, "모집"), post(7, "모집")]
    handlers["GET", PATH] = lambda r: r.fulfill(json=rows)
    login(page, "/me/posts")
    expect(page.locator(".postrow h3")).to_have_count(2)
    expect(page.locator(".post-categories")).to_have_count(0)
    rows.clear()
    with page.expect_response(BASE + PATH + "*"):
        page.reload()
    expect(page.locator(".postrow h3")).to_have_count(0)
    expect(page.locator(".post-categories")).to_have_count(0)
    expect(page.get_by_role("heading", name="내 게시글")).to_be_visible()


def mixed_default(page, handlers):
    rows = [post(6, None), post(5, "학교 행사"), post(4, "카테고리4"), post(3, "카테고리  4")]
    handlers["GET", PATH] = lambda r: r.fulfill(json=rows)
    handlers["GET", PATH + "/5"] = lambda r: r.fulfill(json=rows[1])
    login(page, "/me/posts")
    expect(page.locator(".post-categories button")).to_have_text(["전체", "기본 분류", "학교 행사"])
    expect(page.locator(".postrow small")).to_have_text(["학교 행사"])
    expect(page.locator(".postrow > div > span")).to_have_text([f"사용자 {ME}"] * 4)
    choose(page, "기본 분류")
    expect(page.locator(".postrow h3")).to_have_text(["내 글 6", "내 글 4", "내 글 3"])
    page.locator(".postrow").first.click()
    expect(page.locator("article .meta")).to_be_visible()
    expect(page.locator("article .tag")).to_have_count(0)
    page.locator("main a.back").click()
    expect(button(page, "기본 분류")).to_have_attribute("aria-pressed", "true")
    choose(page, "학교 행사")
    expect(page.locator(".postrow h3")).to_have_text(["내 글 5"])
    page.locator(".postrow").click()
    expect(page.locator("article .tag")).to_have_text("학교 행사")


run(categories_across_pages, return_from_detail, long_or_reserved_label, single_or_empty, mixed_default)
