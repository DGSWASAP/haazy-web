"""Retry a changed setting when a local mock applied the write but its reply was lost."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, field, login, run

PREFS = "/api/users/me/notification-settings"
DEVICES = "/api/push/devices"


def drop_first_reply(handlers, path, values):
    calls = []

    def update(route):
        body = route.request.post_data_json
        calls.append(body)
        values.update(body)
        if len(calls) == 1:
            return route.abort()
        route.fulfill(json=values)

    handlers["PATCH", path] = update
    return calls


def switch_retry(page, handlers, *, device, partial=False):
    prefs = dict(pushEnabled=True, chatEnabled=True, errandEnabled=True)
    mobile = dict(installationId="20000000-0000-4000-8000-000000000301", platform="ANDROID",
                  registered=True, enabled=True, chatEnabled=True, errandEnabled=True, dispatchEnabled=True)
    values = mobile if device else prefs
    path = DEVICES + "/" + mobile["installationId"] if device else PREFS
    handlers["GET", PREFS] = lambda r: r.fulfill(json=prefs)
    handlers["GET", DEVICES] = lambda r: r.fulfill(json=[mobile] if device else [])
    if partial:
        calls = []

        def update(route):
            calls.append(route.request.post_data_json)
            if len(calls) == 1:
                values["errandEnabled"] = False
            else:
                values.update(calls[-1])
            route.fulfill(json=values)

        handlers["PATCH", path] = update
    else:
        calls = drop_first_reply(handlers, path, values)
    login(page, "/settings")
    page.get_by_role("link", name="알림 설정").click()
    panel = page.get_by_role("group", name="Android · 0301") if device else page
    toggle = field(panel, "채팅 알림")
    submit = button(panel, "기기 설정 저장" if device else "저장")
    toggle.uncheck()
    if partial:
        other = field(panel, "심부름 알림")
        other.uncheck()
        submit.click()
        expect(panel.get_by_role("alert")).to_be_visible()
        expect(panel.get_by_text("알림 설정을 저장했어요.")).to_have_count(0)
        expect(toggle).not_to_be_checked()
        expect(other).not_to_be_checked()
        other.check()
        submit.click()
        expect(panel.get_by_text("알림 설정을 저장했어요.")).to_be_visible()
        assert calls == [{"chatEnabled": False, "errandEnabled": enabled} for enabled in (False, True)]
        assert values["chatEnabled"] is False and values["errandEnabled"] is True
        return
    submit.click()
    expect(panel.get_by_role("alert")).to_be_visible()
    assert values["chatEnabled"] is False
    values["errandEnabled"] = False  # Another client changed an unrelated field.
    toggle.check()
    submit.click()
    expect(panel.get_by_text("알림 설정을 저장했어요.")).to_be_visible()
    expect(field(panel, "심부름 알림")).not_to_be_checked()
    expect(toggle).to_be_checked()
    submit.click()
    expect(panel.get_by_text("변경된 설정이 없어요.")).to_be_visible()
    assert calls == [{"chatEnabled": False}, {"chatEnabled": True}]


def account(page, handlers):
    switch_retry(page, handlers, device=False)


def device(page, handlers):
    switch_retry(page, handlers, device=True)


def profile(page, handlers):
    profile = {**DEMO[PROFILE]["json"], "nickname": "원래 별명", "grade": "BRONZE"}
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=profile)
    calls = drop_first_reply(handlers, PROFILE, profile)
    login(page, "/me/edit")
    nickname = field(page, "닉네임")
    nickname.fill("바꾼 별명")
    button(page, "저장").click()
    expect(page.get_by_role("alert")).to_be_visible()
    nickname.fill("원래 별명")
    button(page, "저장").click()
    expect(page).to_have_url(BASE + "/me")
    assert calls == [{"nickname": "바꾼 별명"}, {"nickname": "원래 별명"}]
    assert profile["nickname"] == "원래 별명"


def partial_account(page, handlers):
    switch_retry(page, handlers, device=False, partial=True)


def partial_device(page, handlers):
    switch_retry(page, handlers, device=True, partial=True)


def stale_profile(page, handlers):
    original = {**DEMO[PROFILE]["json"], "nickname": "원래 별명", "grade": "BRONZE"}
    calls = []

    def update(route):
        calls.append(route.request.post_data_json)
        if len(calls) > 1:
            original.update(calls[-1])
        route.fulfill(json=original)

    handlers["GET", PROFILE] = lambda r: r.fulfill(json=original)
    handlers["PATCH", PROFILE] = update
    login(page, "/me")
    page.get_by_role("link", name="프로필 수정").click()
    nickname = field(page, "닉네임")
    nickname.fill("  변경한 이름  ")
    button(page, "저장").click()
    expect(page.locator("main [role=alert]")).to_be_visible()
    expect(nickname).to_have_value("  변경한 이름  ")
    button(page, "저장").click()
    expect(page.get_by_role("heading", name="변경한 이름")).to_be_visible()
    assert calls == [{"nickname": "변경한 이름"}] * 2


run(account, device, profile, partial_account, partial_device, stale_profile)
