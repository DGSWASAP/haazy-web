"""Exercise the existing admin-only review reads with synthetic post and report data."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, ROOT, button, login, run

POST = 9223372036854775691
ACTION = 9223372036854775743
PHOTO = 9007199254740995
HISTORY = "/api/admin/community/moderation"
DETAIL = f"/api/admin/community/posts/{POST}"
PICTURE = DETAIL + f"/photos/{PHOTO}"
PATH = "/admin/post-history"
SCREEN = PATH + "/" + str(POST)
REPORT = "/api/admin/reports/8"
POST_DATA = {"title": "확인할 원문", "content": "합성 게시글", "hidden": True, "photoIds": [PHOTO]}
NOTICE = {
    "id": ACTION, "postId": POST, "rule": "운영 지침", "reason": "합성 조치 사유",
    "createdAt": "2026-12-01T18:35:00Z",
}
ROW = {"notice": NOTICE, "hiddenBy": 27, "canRestore": True}
RESTORED = {
    "notice": {**NOTICE, "id": ACTION - 1, "restoredAt": "2026-12-10T10:10:00Z",
               "restoreReason": "합성 복구 사유"},
    "hiddenBy": 27, "restoredBy": 31, "canRestore": False,
}


def records(content, page=0, more=False):
    return {"page": page, "size": 20, "totalPages": page + 1 + int(more),
            "totalElements": page * 20 + len(content) + int(more),
            "content": content, "hasNext": more}


def detail(handlers, entries):
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=POST_DATA)

    def history(route):
        query = parse_qs(urlsplit(route.request.url).query)
        assert query == {"page": ["0"], "size": ["20"], "postId": [str(POST)]}
        route.fulfill(json=records(entries))

    handlers["GET", HISTORY] = history


def open_list(page, handlers):
    reads = []
    photos = []

    def history(route):
        query = parse_qs(urlsplit(route.request.url).query)
        index = int(query["page"][0])
        assert query["size"] == ["20"]
        reads.append((index, query.get("postId")))
        if query.get("postId"):
            assert query["postId"] == [str(POST)]
            return route.fulfill(json=records([ROW, RESTORED]))
        if index:
            return route.fulfill(json=records([ROW], 1))
        entries = [{**ROW, "notice": {**NOTICE, "postId": i, "id": i}} for i in range(1, 21)]
        route.fulfill(json=records(entries, more=True))

    def photo(route):
        photos.append(1)
        route.fulfill(path=next((ROOT / "demo/media").glob("*.jpg")), content_type="image/jpeg")

    handlers["GET", HISTORY] = history
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=POST_DATA)
    handlers["GET", PICTURE] = photo
    login(page, "/admin")
    page.get_by_role("link", name="게시글 조치 내역", exact=True).press("Enter")
    entries = page.locator(".review-action")
    expect(entries).to_have_count(20)
    button(page, "다음").press("Enter")
    expect(entries).to_have_count(1)
    link = page.get_by_role("link", name=f"게시글 #{POST} 검토", exact=True)
    expect(entries.first).to_be_focused()
    page.keyboard.press("Tab")
    expect(link).to_be_focused()
    link.press("Enter")
    expect(page).to_have_url(BASE + SCREEN)
    expect(page.locator(".review-post")).to_contain_text("숨김 상태")
    expect(entries).to_have_count(2)
    expect(entries.first.locator("time")).to_contain_text("12월 2일")
    expect(entries.last).to_contain_text("복구자 #31")
    expect(entries.last).to_contain_text("합성 복구 사유")
    assert not photos
    button(page, "검토용 사진 1 보기").press("Enter")
    expect(page.get_by_role("img", name="검토용 사진 1")).to_be_visible()
    button(page, "검토용 사진 1 닫기").press("Enter")
    expect(page.locator(".review-post img")).to_have_count(0)
    assert len(photos) == 1
    page.get_by_role("link", name="돌아가기", exact=True).click()
    expect(page).to_have_url(BASE + PATH)
    expect(entries).to_have_count(1)
    expect(page.locator(".pager span")).to_have_text("2페이지")
    assert reads == [(0, None), (1, None), (0, [str(POST)]), (1, None)]


def from_report(page, handlers):
    detail(handlers, [])
    report = {"id": 8, "reason": "확인 요청", "status": "PENDING", "targetId": 71,
              "targetType": "COMMUNITY_COMMENT", "containerId": POST}

    def ticket(route):
        route.fulfill(json={"summary": {"report": report}, "target": {"available": False}})

    handlers["GET", REPORT] = ticket
    login(page, "/admin/reports/8")
    link = page.get_by_role("link", name="신고 게시글 검토", exact=True)
    expect(link).to_have_attribute("href", SCREEN)
    link.press("Enter")
    expect(page.locator(".review-post h2")).to_have_text("확인할 원문")
    expect(page.get_by_text("게시글 조치 내역이 없어요.", exact=True)).to_be_visible()
    report.pop("containerId")
    page.get_by_role("link", name="돌아가기", exact=True).press("Enter")
    expect(page).to_have_url(BASE + "/admin/reports/8")
    expect(page.get_by_text("확인 요청", exact=True)).to_be_visible()
    expect(link).to_have_count(0)
    report.update(targetType="COMMUNITY_POST", targetId=POST)
    login_after = page.reload()
    assert login_after.ok
    expect(link).to_have_attribute("href", SCREEN)


def absent_original(page, handlers):
    detail(handlers, [RESTORED])
    handlers["GET", DETAIL] = lambda r: r.fulfill(status=404, json={})
    login(page, SCREEN)
    expect(page.get_by_text("게시글 원문을 찾을 수 없어요.", exact=True)).to_be_visible()
    expect(page.locator(".review-action")).to_contain_text("합성 복구 사유")
    expect(page.locator(".review-post img")).to_have_count(0)


def wrong_post(page, handlers):
    entries = [{**ROW, "notice": {**NOTICE, "postId": POST - 1}}]
    detail(handlers, entries)
    login(page, SCREEN)
    expect(page.locator("main [role=alert]")).to_contain_text("게시글 검토 정보를 확인하지 못했습니다.")
    expect(page.locator(".review-post")).to_have_count(0)
    expect(page.locator(".review-action")).to_have_count(0)
    entries[:] = [ROW]
    button(page, "다시 시도").press("Enter")
    expect(page.locator(".review-action")).to_contain_text("합성 조치 사유")


def photo_denied(page, handlers):
    detail(handlers, [ROW])
    handlers["GET", PICTURE] = lambda r: r.fulfill(status=403, json={})
    login(page, SCREEN)
    button(page, "검토용 사진 1 보기").press("Enter")
    expect(page.locator("main [role=alert]")).to_contain_text("검토 권한")
    expect(page.locator(".review-post,.review-action")).to_have_count(0)
    handlers["GET", DETAIL] = lambda r: r.fulfill(status=403, json={})
    button(page, "다시 확인").press("Enter")
    expect(button(page, "다시 시도")).to_be_visible()
    expect(page.locator(".review-post,.review-action")).to_have_count(0)
    detail(handlers, [RESTORED])
    button(page, "다시 시도").press("Enter")
    expect(page.locator(".review-action")).to_contain_text("합성 복구 사유")
    expect(page.locator(".review-post img")).to_have_count(0)


def list_denied(page, handlers):
    def history(route):
        query = parse_qs(urlsplit(route.request.url).query)
        if query["page"] == ["0"]:
            return route.fulfill(json=records([ROW], more=True))
        route.fulfill(status=403, json={})

    handlers["GET", HISTORY] = history
    login(page, PATH)
    expect(page.locator(".review-action")).to_contain_text("합성 조치 사유")
    button(page, "다음").press("Enter")
    expect(button(page, "다시 시도")).to_be_visible()
    expect(page.locator(".review-post,.review-action")).to_have_count(0)


def cancel_photo(page, handlers):
    pending = []
    detail(handlers, [ROW])
    handlers["GET", PICTURE] = pending.append
    login(page, SCREEN)
    with page.expect_request(BASE + PICTURE):
        button(page, "검토용 사진 1 보기").press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + PICTURE):
        button(page, "검토용 사진 1 닫기").press("Enter")
    pending.pop().abort()
    expect(page.locator(".review-post img")).to_have_count(0)


def ordinary_member(page, handlers):
    # The harness fails on any request for admin content without an explicit handler.
    login(page, SCREEN)
    expect(page.get_by_role("heading", name="관리자 권한이 필요합니다.")).to_be_visible()
    expect(page.locator(".review-post,.review-action")).to_have_count(0)


run(open_list, from_report, absent_original, wrong_post, photo_denied, list_denied, cancel_photo, admin=True)
run(ordinary_member)
