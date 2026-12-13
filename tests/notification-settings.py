"""Account and per-device push preferences in a browser with synthetic devices."""
from isolated_web import button, expect, login, run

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


run(device_names)
