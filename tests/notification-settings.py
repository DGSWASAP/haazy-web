"""Account and per-device push preferences in a browser with synthetic devices."""
from isolated_web import button, expect, field, login, run

DEVICES = "/api/push/devices"
PREFERENCES = "/api/users/me/notification-settings"


def device(index):
    return dict(installationId=f"20000000-0000-4000-8000-{index:012}", platform="ANDROID",
                registered=True, enabled=True, chatEnabled=True, errandEnabled=True,
                updatedAt=f"2026-12-{index + 10}T08:30:00Z", dispatchEnabled=True)


def device_names(page, handlers):
    devices = [device(1), device(2)]
    devices[0]["registered"] = False
    for item in devices:
        item["dispatchEnabled"] = False
    handlers["GET", DEVICES] = lambda r: r.fulfill(json=devices)
    login(page, "/me")
    page.get_by_role("link", name="계정 설정").click()
    page.get_by_role("link", name="알림 설정").click()
    expect(page.get_by_text("서버의 푸시 발송이 꺼져", exact=False)).to_be_visible()
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    for index in [1, 2]:
        name = f"Android · {index:04}"
        group = page.get_by_role("group", name=name)
        expect(group.locator("time")).to_contain_text("2026")
        expect(group.get_by_text("다시 등록", exact=False)).to_have_count(int(index == 1))
        remove = button(group, "등록 해제")
        expect(remove).to_have_accessible_description(name)
        remove.press("Enter")
        assert name in dialogs[-1]


def account_preferences(page, handlers):
    settings = dict(pushEnabled=True, chatEnabled=True, errandEnabled=True, noticeEnabled=True)
    writes = []

    def update(route):
        writes.append(route.request.post_data_json)
        settings.update(writes[-1])
        route.fulfill(json=settings)

    handlers["GET", PREFERENCES] = lambda r: r.fulfill(json=settings)
    handlers["PATCH", PREFERENCES] = update
    login(page, "/settings/notifications")
    field(page, "채팅 알림").uncheck()
    settings["noticeEnabled"] = False  # Another client changed only notices.
    handlers["GET", PREFERENCES] = lambda r: r.fulfill(status=503, json={})
    button(page, "저장").click()
    expect(page.get_by_text("알림 설정을 저장했어요.")).to_be_visible()
    expect(field(page, "공지 알림")).not_to_be_checked()
    button(page, "저장").click()
    expect(page.get_by_text("변경된 설정이 없어요.")).to_be_visible()
    assert writes == [{"chatEnabled": False}]


def device_drafts(page, handlers):
    devices = [device(1), device(2)]
    path = DEVICES + "/" + devices[0]["installationId"]
    held = []
    handlers["GET", DEVICES] = lambda r: r.fulfill(json=devices)
    handlers["PATCH", path] = held.append
    handlers["DELETE", path] = lambda r: r.fulfill(status=204)
    page.on("dialog", lambda d: d.accept())
    login(page, "/settings/notifications")
    first = page.get_by_role("group", name="Android · 0001")
    second = page.get_by_role("group", name="Android · 0002")
    field(first, "채팅 알림").uncheck()
    field(second, "심부름 알림").uncheck()
    with page.expect_request(lambda r: r.method == "PATCH"):
        button(first, "기기 설정 저장").click()
    expect(button(first, "등록 해제")).to_be_disabled()
    expect(button(second, "기기 설정 저장")).to_be_enabled()
    route = held.pop()
    assert route.request.post_data_json == {"chatEnabled": False}
    route.fulfill(json={**devices[0], "chatEnabled": False, "errandEnabled": False})
    expect(first).to_contain_text("저장했어요")
    expect(field(first, "심부름 알림")).not_to_be_checked()
    expect(field(second, "심부름 알림")).not_to_be_checked()
    button(first, "등록 해제").click()
    expect(first).to_have_count(0)
    expect(field(second, "심부름 알림")).not_to_be_checked()
    other = DEVICES + "/" + devices[1]["installationId"]
    handlers["DELETE", other] = held.append
    button(second, "등록 해제").evaluate("el => el.scrollIntoView({block: 'end'})")
    with page.expect_request(lambda r: r.method == "DELETE"):
        button(second, "등록 해제").click()
    expect(button(second, "기기 설정 저장")).to_be_disabled()
    expect(field(second, "심부름 알림")).to_be_disabled()
    held.pop().fulfill(status=503, json={})
    error = second.get_by_role("alert")
    expect(error).to_be_in_viewport()
    assert error.evaluate("""el => {
        const pad = parseFloat(getComputedStyle(document.documentElement).scrollPaddingBottom) || 0;
        const bounds = el.getBoundingClientRect();
        return bounds.top >= -1 && bounds.bottom <= innerHeight - pad + 1;
    }""")
    expect(button(second, "기기 설정 저장")).to_be_enabled()
    expect(field(second, "심부름 알림")).not_to_be_checked()
    handlers["PATCH", other] = lambda r: r.fulfill(status=404, json={"code": "PUSH_DEVICE_NOT_FOUND"})
    button(second, "기기 설정 저장").click()
    expect(second).to_have_count(0)
    expect(page.get_by_text("기기를 찾을 수 없어", exact=False)).to_be_visible()
    expect(page.get_by_text("등록된 모바일 기기가 없어요.")).to_be_visible()


def removal_notice(page, handlers):
    devices = [device(i) for i in range(1, 6)]
    handlers["GET", DEVICES] = lambda r: r.fulfill(json=devices)
    path = DEVICES + "/" + devices[3]["installationId"]
    handlers["DELETE", path] = lambda r: r.fulfill(status=204)
    page.on("dialog", lambda d: d.accept())
    login(page, "/me")
    page.get_by_role("link", name="계정 설정").click()
    page.get_by_role("link", name="알림 설정").click()
    fourth = page.get_by_role("group", name="Android · 0004")
    fifth = page.get_by_role("group", name="Android · 0005")
    field(fifth, "심부름 알림").uncheck()
    button(fourth, "등록 해제").click()
    result = page.get_by_text("Android · 0004 기기 등록을 해제했어요.")
    expect(result).to_be_in_viewport(ratio=1)
    expect(result).to_be_focused()
    page.keyboard.press("Tab")
    expect(field(fifth, "이 기기에서 받기")).to_be_focused()
    expect(field(fifth, "심부름 알림")).not_to_be_checked()


run(device_names, account_preferences, device_drafts, removal_notice)
