"""Only an admin viewing a chat report may request its conversation or photos."""
import json
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, login, run

REPORT = 9223372036854775690
TARGET = 9223372036854775731
SENDER = 9223372036854775788
ADMIN = "/api/admin/reports"
DETAIL = ADMIN + "/" + str(REPORT)
MESSAGES = DETAIL + "/messages"
PHOTO = MESSAGES + f"/{TARGET + 1}/photo"
JPEG = (ROOT / "demo/media" / DEMO["/api/errands/6/photos/1"]["media"]).read_bytes()
REPORT_ROW = {
    "id": REPORT, "reason": "대화 확인 요청", "status": "PENDING",
    "targetType": "CHAT_MESSAGE", "targetId": TARGET,
}
SAMPLE = {
    "id": TARGET, "kind": "TEXT", "createdAt": "2026-12-10T12:34:56.124000",
    "sender": {"nickname": "한빛", "id": SENDER, "avatarId": "default"},
    "content": "신고된 합성 문장", "photoAvailable": False,
}
PICTURE = {**SAMPLE, "id": TARGET + 1, "kind": "PHOTO", "content": "", "photoAvailable": True}


def reply(route, value):
    route.fulfill(body=json.dumps(value, ensure_ascii=False), content_type="application/json")


def batch(content, page=0, more=False):
    return {
        "page": page, "size": 20, "hasNext": more,
        "totalElements": (page + 1) * 20 + 1 if more else page * 20 + len(content),
        "totalPages": page + 2 if more else page + bool(content), "content": content,
    }


def records(handlers, row=REPORT_ROW):
    summary = {"report": row}
    handlers["GET", ADMIN] = lambda route: reply(route, batch([summary]))
    handlers["GET", DETAIL] = lambda route: reply(route, {
        "summary": summary, "target": {"available": True, "text": "합성 대상 미리보기"},
    })


def open_report(page, handlers, row=REPORT_ROW):
    records(handlers, row)
    login(page, "/admin")
    page.get_by_role("link", name="신고 처리").click()
    page.locator(f'a[href="/admin/reports/{REPORT}"]').click()
    expect(page.get_by_text("합성 대상 미리보기")).to_be_visible()
    expect(button(page, "처리 결과 저장")).to_be_visible()


def panel(page):
    return page.get_by_role("region", name="신고 대화 기록")


def read_and_page(page, handlers):
    calls = []
    page.add_init_script("""window.revoked = [];
      const release=URL.revokeObjectURL;
      URL.revokeObjectURL=(url)=>{revoked.push(url);release.call(URL,url)};""")

    def messages(route):
        params = parse_qs(urlsplit(route.request.url).query)
        index = int(params["page"][0])
        assert params == {"page": [str(index)], "size": ["20"]}
        calls.append(index)
        if index:
            reply(route, batch([{**SAMPLE, "id": TARGET+3, "content": "마지막 합성 문장"}], 1))
            return
        previous = [{**SAMPLE, "id": TARGET-17+i, "content": f"이전 문장 {i}"} for i in range(17)]
        reply(route, batch([
            *previous, SAMPLE, PICTURE,
            {**PICTURE, "id": TARGET+2, "photoAvailable": False, "sender": None},
        ], more=True))

    def photo(route):
        calls.append("photo")
        route.fulfill(body=JPEG, content_type="image/jpeg")

    handlers["GET", MESSAGES] = messages
    handlers["GET", PHOTO] = photo
    open_report(page, handlers)
    toggle = button(page, "전체 대화 기록 보기")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    assert not calls
    toggle.press("Enter")
    region = panel(page)
    expect(region.get_by_role("listitem")).to_have_count(20)
    target = region.locator('[data-reported="true"]')
    expect(target).to_have_count(1)
    expect(target).to_contain_text("신고된 메시지")
    expect(target).to_contain_text("신고된 합성 문장")
    expect(target.locator("time")).to_contain_text("12:34")
    expect(target.locator("a")).to_have_attribute("href", "/members/" + str(SENDER))
    expect(region.get_by_text("보낸 사람 정보 없음")).to_be_visible()
    expect(region.get_by_text("삭제된 사진")).to_be_visible()
    expect(button(page, "사진 보기")).to_have_count(1)
    assert calls == [0]
    button(page, "사진 보기").press("Enter")
    image = region.get_by_role("img", name="신고 대화의 사진")
    expect(image).to_be_visible()
    url = image.get_attribute("src")
    assert url.startswith("blob:") and image.evaluate("e => e.naturalWidth > 100")
    assert image.bounding_box()["height"] <= 360
    assert not region.locator("a[download]").count()
    button(page, "사진 닫기").press("Enter")
    page.wait_for_function("url => revoked.includes(url)", arg=url)
    button(page, "사진 보기").press("Enter")
    expect(image).to_be_visible()
    url = image.get_attribute("src")
    button(page, "다음").press("Enter")
    expect(region.get_by_text("마지막 합성 문장")).to_be_visible()
    expect(region.get_by_role("listitem")).to_be_focused()
    expect(region.get_by_text("신고된 합성 문장")).to_have_count(0)
    expect(button(page, "다음")).to_be_disabled()
    page.wait_for_function("url => revoked.includes(url)", arg=url)
    button(page, "이전").press("Enter")
    expect(region.get_by_role("listitem")).to_have_count(20)
    expect(button(page, "사진 보기")).to_be_visible()
    assert calls == [0, "photo", "photo", 1, 0]
    button(page, "대화 기록 닫기").click()
    expect(region.get_by_role("listitem")).to_have_count(0)
    assert "신고된 합성 문장" not in page.evaluate(
        "JSON.stringify([history.state,localStorage,sessionStorage])")


def cancel_and_reopen(page, handlers):
    pending = []
    handlers["GET", MESSAGES] = pending.append
    open_report(page, handlers)
    with page.expect_request(BASE + MESSAGES + "?*"):
        button(page, "전체 대화 기록 보기").click()
    expect(panel(page).get_by_role("status")).to_be_visible()
    with page.expect_event("requestfailed", predicate=lambda r: urlsplit(r.url).path == MESSAGES):
        button(page, "대화 기록 닫기").click()
    handlers["GET", MESSAGES] = lambda route: reply(route, batch([]))
    button(page, "전체 대화 기록 보기").click()
    expect(panel(page).get_by_text("저장된 대화가 없습니다.")).to_be_visible()
    pending.pop().abort()
    expect(panel(page).get_by_role("listitem")).to_have_count(0)


def malformed_and_retry(page, handlers):
    replies = [batch([SAMPLE], 1), batch([SAMPLE, SAMPLE]), batch([{**SAMPLE, "id": 0}]), batch([SAMPLE])]
    handlers["GET", MESSAGES] = lambda route: reply(route, replies.pop(0))
    open_report(page, handlers)
    button(page, "전체 대화 기록 보기").click()
    for _ in range(3):
        expect(panel(page).get_by_role("alert")).to_contain_text("불러올 수 없어요")
        expect(panel(page).get_by_text("신고된 합성 문장")).to_have_count(0)
        with page.expect_response(BASE + MESSAGES + "?*"):
            button(page, "대화 기록 다시 불러오기").press("Enter")
    expect(panel(page).get_by_text("신고된 합성 문장")).to_be_visible()
    assert not replies


def denied_and_failed_photos(page, handlers):
    handlers["GET", MESSAGES] = lambda route: reply(route, batch([SAMPLE, PICTURE]))
    handlers["GET", PHOTO] = lambda r: r.fulfill(body=JPEG, content_type="text/plain")
    open_report(page, handlers)
    button(page, "전체 대화 기록 보기").click()
    button(page, "사진 보기").click()
    expect(panel(page).get_by_role("alert")).to_contain_text("사진을 확인할 수 없어요")
    button(page, "사진 닫기").press("Enter")
    handlers["GET", PHOTO] = lambda r: r.fulfill(status=403, json={})
    button(page, "사진 보기").press("Enter")
    expect(panel(page).get_by_role("alert")).to_contain_text("권한")
    expect(button(page, "전체 대화 기록 보기")).to_be_focused()
    expect(panel(page).get_by_text("신고된 합성 문장")).to_have_count(0)
    expect(panel(page).get_by_role("img")).to_have_count(0)


def leave_during_photo(page, handlers):
    pending = []
    handlers["GET", MESSAGES] = lambda route: reply(route, batch([PICTURE]))
    handlers["GET", PHOTO] = pending.append
    open_report(page, handlers)
    button(page, "전체 대화 기록 보기").click()
    with page.expect_request(BASE + PHOTO):
        button(page, "사진 보기").click()
    with page.expect_event("requestfailed", predicate=lambda r: urlsplit(r.url).path == PHOTO):
        page.go_back()
    pending.pop().abort()
    expect(page).to_have_url(BASE + "/admin/reports")
    expect(panel(page)).to_have_count(0)


def other_report(page, handlers):
    open_report(page, handlers, {**REPORT_ROW, "targetType": "COMMUNITY_POST"})
    expect(panel(page)).to_have_count(0)


def member(page, handlers):
    handlers["GET", f"/api/users/me/reports/{REPORT}"] = lambda r: reply(r, REPORT_ROW)
    login(page, f"/me/reports/{REPORT}")
    expect(page.get_by_role("heading", name="채팅 메시지")).to_be_visible()
    expect(panel(page)).to_have_count(0)
    page.goto(BASE + f"/admin/reports/{REPORT}")
    expect(page.get_by_role("heading", name="관리자 권한이 필요합니다.")).to_be_visible()
    expect(panel(page)).to_have_count(0)


run(member)
run(read_and_page, cancel_and_reopen, malformed_and_retry, denied_and_failed_photos,
    leave_during_photo, other_report, admin=True)
