"""Version-dependent detail actions wait for a fresh errand after conflict."""
from playwright.sync_api import expect

from isolated_web import DEMO, button, login, run

PATH = "/api/errands/5"
APPS = PATH + "/applications"


def stale_detail(page, handlers, *, selection, empty=False):
    handlers["GET", APPS] = lambda r: r.fulfill(json={
        "content": [{"id": 1, "errandId": 5, "status": "APPLIED", "applicantNickname": "합성 신청자"}],
        "page": 0, "totalPages": 1,
    })
    path = APPS + "/1/select" if selection else PATH + "/cancellation-requests"
    handlers["POST", path] = lambda r: r.fulfill(
        status=503 if selection else 409, json={} if selection else {
            "code": "ERRAND_STATE_CONFLICT", "message": "진행 상태가 바뀌었어요.",
        })
    if empty:
        handlers["POST", path] = lambda r: r.fulfill(status=204)
    page.on("dialog", lambda d: d.accept())
    login(page, "/errands/5")
    edit = page.get_by_role("link", name="수정", exact=True)
    remove = button(page, "삭제")
    expect(edit).to_be_visible()
    expect(remove).to_be_enabled()
    choose = button(page, "선정")
    page.get_by_text("취소 요청", exact=True).click()
    page.get_by_label("취소 사유").fill("일정 변경")
    cancel = button(page, "취소 요청 보내기")
    (choose if selection else cancel).press("Enter")
    refresh = button(page, "최신 상태 확인")
    expect(refresh).to_be_enabled()
    expect(choose).to_be_disabled()
    expect(remove).to_be_disabled()
    expect(edit).to_have_count(0)
    expect(cancel).to_be_disabled()
    refresh.press("Enter")
    expect(refresh).to_have_count(0)
    expect(choose).to_be_enabled()
    expect(remove).to_be_enabled()
    expect(edit).to_be_visible()
    page.get_by_text("취소 요청", exact=True).click()
    expect(cancel).to_be_enabled()


def changed(page, handlers):
    stale_detail(page, handlers, selection=False)


def unconfirmed(page, handlers):
    stale_detail(page, handlers, selection=True)


def missing_reply(page, handlers):
    stale_detail(page, handlers, selection=True, empty=True)


run(changed, unconfirmed, missing_reply)
