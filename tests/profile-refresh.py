"""Refresh the signed-in profile in place with isolated fixture responses."""
from isolated_web import BASE, DEMO, PROFILE, button, expect, field, login, run

REFRESH = "내 정보 새로고침"
MEMBER = {**DEMO[PROFILE]["json"], "grade": "BRONZE", "nickname": "원래 별명",
          "id": 9007199254740993, "pointBalance": 300}


def start(page, handlers):
    initial = []

    def load(route):
        initial.append(route.request.method)
        route.fulfill(json=MEMBER)

    handlers["GET", "/api/errands/me"] = lambda r: r.fulfill(json={
        "content": [], "number": 0, "size": 1, "totalPages": 0, "totalElements": 0,
    })
    handlers["GET", PROFILE] = load
    login(page, "/me")
    expect(page.get_by_role("heading", name=MEMBER["nickname"])).to_be_visible()
    expect(button(page, REFRESH)).to_be_enabled()
    assert initial == ["GET"]
    pending = []
    handlers["GET", PROFILE] = pending.append
    return pending, button(page, REFRESH)


def refresh(page, handlers):
    pending, reload = start(page, handlers)
    handlers["GET", "/api/points/me/summary"] = lambda r: r.fulfill(json={
        "confirmedBalance": 12345, "communityPostCount": 42, "completedErrandCount": 10,
    })
    with page.expect_request(BASE + PROFILE):
        reload.press("Enter")
    expect(reload).to_be_disabled()
    expect(reload).to_be_focused()
    reload.dispatch_event("click")
    reload.dispatch_event("click")
    expect(page.locator(".profilecard h2")).to_have_text("원래 별명")
    assert len(pending) == 1
    pending.pop().fulfill(json={
        **MEMBER, "nickname": "바뀐 별명", "pointBalance": 12345,
        "communityPostCount": 42, "completedErrandCount": 10,
    })
    expect(reload).to_be_enabled()
    expect(reload).to_be_focused()
    expect(page.locator(".profilecard h2")).to_have_text("바뀐 별명")
    expect(page.locator(".profilemetrics b")).to_have_text(["12,345", "10", "42"])
    expect(page.locator(".accountlink")).to_have_attribute("aria-label", "바뀐 별명 마이페이지")
    assert not pending


def retry(page, handlers):
    pending, reload = start(page, handlers)
    with page.expect_request(BASE + PROFILE):
        reload.click()
    expect(reload).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(page.get_by_text("최신 회원 정보를 불러오지 못해 이전 정보를 표시하고 있어요.", exact=False)).to_be_visible()
    expect(page.locator(".profilecard h2")).to_have_text("원래 별명")
    retry_button = button(page, "다시 시도")
    with page.expect_request(BASE + PROFILE):
        retry_button.press("Enter")
    expect(retry_button).to_be_disabled()
    expect(reload).to_be_disabled()
    pending.pop().fulfill(json={**MEMBER, "nickname": "다시 불러옴"})
    expect(page.locator(".profilecard h2")).to_have_text("다시 불러옴")
    expect(retry_button).to_have_count(0)
    expect(reload).to_be_enabled()


def reject(page, handlers):
    for invalid in ({"json": {**MEMBER, "id": MEMBER["id"] + 1}}, {"status": 403, "json": {}}):
        pending, reload = start(page, handlers)
        with page.expect_request(BASE + PROFILE):
            reload.click()
        expect(reload).to_be_disabled()
        pending.pop().fulfill(**invalid)
        expect(page.get_by_role("alert")).to_contain_text("회원 정보")
        expect(page.locator(".shell")).to_have_count(0)
        expect(button(page, "로그아웃")).to_be_enabled()
        page.evaluate("sessionStorage.clear()")


def late_refresh(page, handlers):
    pending, reload = start(page, handlers)
    with page.expect_request(BASE + PROFILE):
        reload.click()
    page.get_by_role("link", name="프로필 수정").click()
    field(page, "닉네임").fill("수정 초안")
    pending.pop().fulfill(json={**MEMBER, "nickname": "갱신된 별명", "introduction": "최신 자기소개"})
    expect(page.get_by_role("textbox", name="자기소개", exact=True)).to_have_value("최신 자기소개")
    expect(field(page, "닉네임")).to_have_value("수정 초안")
    expect(page.locator(".accountlink")).to_have_attribute("aria-label", "갱신된 별명 마이페이지")


def saving(page, handlers):
    pending, reload = start(page, handlers)
    writes = []
    handlers["PATCH", PROFILE] = writes.append
    page.get_by_role("link", name="프로필 수정").click()
    field(page, "닉네임").fill("수정한 별명")
    with page.expect_request(lambda r: r.method == "PATCH"):
        button(page, "저장").press("Enter")
    expect(button(page, "처리 중…")).to_be_disabled()
    page.go_back()
    expect(reload).to_be_enabled()
    reload.press("Enter")
    expect(page.get_by_text("프로필을 저장 중이에요.", exact=False).first).to_be_visible()
    assert not pending and len(writes) == 1
    saved = {**MEMBER, "nickname": "수정한 별명"}
    with page.expect_request(BASE + PROFILE):
        writes.pop().fulfill(json=saved)
    expect(reload).to_be_disabled()
    assert len(pending) == 1
    pending.pop().fulfill(json=saved)
    expect(reload).to_be_enabled()
    expect(page.locator(".profilecard h2")).to_have_text("수정한 별명")


run(refresh, retry, reject, late_refresh, saving)
