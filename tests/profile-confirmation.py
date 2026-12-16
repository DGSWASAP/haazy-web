"""Missing profile fields must not be mistaken for a confirmed clear or default icon."""
from isolated_web import BASE, DEMO, PROFILE, button, expect, login, run


def verify(page, handlers, key, label, value):
    saved = {**DEMO[PROFILE]["json"], "introduction": "기존 소개", "avatarId": "heart"}
    sent = []

    def patch(route):
        changes = route.request.post_data_json
        sent.append(changes)
        response = {**saved, **changes}
        if len(sent) == 1:
            response.pop(key)
        elif len(sent) == 2:
            response[key] = None
        elif len(sent) == 3:
            response[key] = 0
        else:
            # A simultaneous change to an unrelated field should not prevent confirmation.
            response["nickname"] = "새 별명"
            saved.update(response)
        route.fulfill(json=response)

    handlers["GET", PROFILE] = lambda r: r.fulfill(json=saved)
    handlers["PATCH", PROFILE] = patch
    login(page, "/me/edit")
    control = page.get_by_role("combobox" if key == "avatarId" else "textbox", name=label, exact=True)
    if key == "avatarId":
        control.select_option(value)
    else:
        control.fill(value)
    save = button(page, "저장")
    for attempt in range(1, 4):
        with page.expect_response(lambda r: r.request.method == "PATCH"):
            save.click()
        expect(save).to_be_enabled()
        expect(page.locator("main [role=alert]")).to_contain_text("저장 결과")
        expect(page).to_have_url(BASE + "/me/edit")
        expect(control).to_have_value(value)
        assert sent == [{key: value}] * attempt
    save.press("Enter")
    expect(page).to_have_url(BASE + "/me")
    expect(page.get_by_role("heading", name="새 별명", exact=True)).to_be_visible()
    assert sent == [{key: value}] * 4


def clear_intro(page, handlers):
    verify(page, handlers, "introduction", "자기소개", "")


def default_icon(page, handlers):
    verify(page, handlers, "avatarId", "프로필 아이콘", "default")


run(clear_intro, default_icon)
