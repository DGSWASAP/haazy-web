"""Member IDs in API records can be decimal strings or safe integers."""
from playwright.sync_api import expect

from isolated_web import DEMO, PROFILE, button, login, run

ME = DEMO[PROFILE]["json"]["id"]


def my_posts(page, handlers):
    posts = [dict(id=i, authorId=author, title=f"커뮤니티 글 {i}", content="내용")
             for i, author in enumerate([ME, str(ME), str(ME + 1), None], 1)]
    handlers["GET", "/community/posts"] = lambda r: r.fulfill(json=posts)
    login(page, "/me")
    page.get_by_role("link", name="내 게시글").click()
    expect(page.locator(".postrow h3")).to_have_text(["커뮤니티 글 1", "커뮤니티 글 2"])


def requested(page, handlers):
    path = "/api/errands/5"
    item = {**DEMO[path]["json"], "requesterId": str(ME)}
    handlers["GET", path] = lambda r: r.fulfill(json=item)
    login(page, "/errands/5")
    expect(page.get_by_role("link", name="수정", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="신청자")).to_be_visible()
    expect(button(page, "도움 신청")).to_have_count(0)


def performing(page, handlers):
    path = "/api/errands/4"
    item = {**DEMO[path]["json"], "status": "IN_PROGRESS",
            "requesterId": str(ME + 1), "performerId": str(ME)}
    handlers["GET", path] = lambda r: r.fulfill(json=item)
    handlers["GET", path + "/workflow"] = lambda r: r.fulfill(json={
        "errandId": "4", "workflowStatus": "IN_PROGRESS",
        "permissions": {"canRequestCompletion": True, "canRequestCancellation": False},
    })
    login(page, "/errands/4")
    expect(button(page, "완료 요청")).to_be_visible()
    expect(page.get_by_text("취소 요청", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="수정", exact=True)).to_have_count(0)


def large_requester(page, handlers):
    number = 9007199254740993
    path = "/api/errands/5"
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={**DEMO[PROFILE]["json"], "id": number})
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], "requesterId": number})
    login(page, "/errands/5")
    expect(page.get_by_role("heading", name="신청자")).to_be_visible()
    expect(button(page, "도움 신청")).to_have_count(0)


def lost_author(page, handlers):
    path = "/lost/items/3"
    item = {**DEMO[path]["json"], "authorId": str(ME), "title": "작성한 분실물"}
    handlers["GET", "/lost/items"] = lambda r: r.fulfill(json=[item])
    handlers["GET", path] = lambda r: r.fulfill(json=item)
    login(page, "/lost")
    link = page.locator(".foundcard")
    expect(link).to_have_attribute("href", "/lost/3")
    link.click()
    expect(page.get_by_role("link", name="수정", exact=True)).to_be_visible()
    expect(button(page, "완료 처리")).to_be_enabled()


run(my_posts, requested, performing, large_requester, lost_author)
