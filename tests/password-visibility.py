"""Exercise user-controlled visibility without submitting to any real service."""
import secrets

from isolated_web import BASE, button, expect, field, login, run


def secret():
    return "Aa1!" + secrets.token_hex(10)


def exercise(page, label, autocomplete):
    target = field(page, label)
    value = secret()
    expect(target).to_have_attribute("type", "password")
    expect(target).to_have_attribute("autocomplete", autocomplete)
    target.fill(value)
    toggle = button(page, label + " 표시")
    expect(toggle).to_have_attribute("aria-controls", target.get_attribute("id"))
    before = target.bounding_box()
    page.keyboard.press("Tab")
    expect(toggle).to_be_focused()
    page.keyboard.press("Space")
    expect(target).to_have_attribute("type", "text")
    expect(target).to_have_attribute("autocomplete", autocomplete)
    expect(target).to_have_attribute("spellcheck", "false")
    assert target.input_value() == value
    hide = button(page, label + " 숨기기")
    expect(hide).to_be_focused()
    assert target.bounding_box()["width"] == before["width"]
    assert target.bounding_box()["x"] + before["width"] <= hide.bounding_box()["x"]
    assert hide.bounding_box()["width"] >= 40
    page.keyboard.press("Escape")
    expect(target).to_have_attribute("type", "password")
    toggle.click()
    expect(target).to_have_attribute("type", "text")
    hide.click()
    expect(target).to_have_attribute("type", "password")
    assert target.input_value() == value
    assert value not in page.evaluate("JSON.stringify([history.state, sessionStorage, localStorage, location.href])")
    return target


def sign_in(page, handlers):
    held = []
    handlers["POST", "/auth/user/login"] = held.append
    page.goto(BASE + "/login")
    field(page, "학교 이메일").fill("visibility@example.invalid")
    pwd = exercise(page, "비밀번호", "current-password")
    assert not held
    toggle = button(page, "비밀번호 표시")
    toggle.click()
    expect(pwd).to_have_attribute("type", "text")
    page.get_by_role("heading", level=1).click()
    expect(pwd).to_have_attribute("type", "password")
    for event in ("visibilitychange", "pagehide", "blur"):
        toggle.click()
        expect(pwd).to_have_attribute("type", "text")
        page.evaluate("name => (name === 'visibilitychange' ? document : window).dispatchEvent(new Event(name))", event)
        expect(pwd).to_have_attribute("type", "password")
    toggle.press("Enter")
    pwd.focus()
    expect(pwd).to_have_attribute("type", "text")
    with page.expect_request(BASE + "/auth/user/login"):
        pwd.press("Enter")
    expect(pwd).to_be_disabled()
    expect(pwd).to_have_attribute("type", "password")
    assert len(held) == 1 and held[0].request.post_data_json["password"] == pwd.input_value()
    held[0].fulfill(status=400, json={})
    expect(toggle).to_be_enabled()
    expect(pwd).to_have_attribute("type", "password")


def sign_up(page, handlers):
    start = "/auth/user/email-verification/"
    handlers["POST", start + "send"] = lambda r: r.fulfill(status=204)
    handlers["POST", start + "confirm"] = lambda r: r.fulfill(json={
        "verificationToken": secrets.token_hex(20), "expiresIn": 120,
    })
    page.goto(BASE + "/signup")
    field(page, "학교 이메일").fill("visibility@dgsw.hs.kr")
    button(page, "인증번호 보내기").click()
    field(page, "인증번호").fill("123456")
    button(page, "인증하기").click()
    password = exercise(page, "비밀번호", "new-password")
    button(page, "비밀번호 표시").press("Enter")
    expect(password).to_have_attribute("type", "text")
    expect(field(page, "비밀번호 확인")).to_have_attribute("type", "password")
    exercise(page, "비밀번호 확인", "new-password")
    expect(password).to_have_attribute("type", "password")


def reset_password(page, handlers):
    start = "/auth/user/password-reset/otp/"
    handlers["POST", start + "send"] = lambda r: r.fulfill(status=204)
    handlers["POST", start + "verify"] = lambda r: r.fulfill(json={
        "resetToken": secrets.token_urlsafe(32), "expiresIn": 120,
    })
    page.goto(BASE + "/login")
    page.get_by_role("link", name="비밀번호 찾기").click()
    field(page, "학교 이메일").fill("visibility@dgsw.hs.kr")
    button(page, "재설정 코드 요청").click()
    field(page, "재설정 코드").fill("123456")
    button(page, "코드 확인").click()
    password = exercise(page, "새 비밀번호", "new-password")
    confirm = exercise(page, "새 비밀번호 확인", "new-password")
    button(page, "새 비밀번호 표시").click()
    confirm.click()
    expect(password).to_have_attribute("type", "text")
    expect(confirm).to_have_attribute("type", "password")
    button(page, "새 비밀번호 확인 표시").press("Enter")
    page.keyboard.press("Tab")
    page.locator("#reset-password-rule").click()
    expect(password).to_have_attribute("type", "text")
    expect(confirm).to_have_attribute("type", "text")
    button(page, "새 비밀번호 숨기기").click()
    expect(password).to_have_attribute("type", "password")
    expect(confirm).to_have_attribute("type", "text")
    button(page, "새 비밀번호 확인 숨기기").press("Space")
    expect(confirm).to_have_attribute("type", "password")
    button(page, "새 비밀번호 표시").click()
    button(page, "새 비밀번호 확인 표시").click()
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(password).to_have_attribute("type", "password")
    expect(confirm).to_have_attribute("type", "password")
    button(page, "새 비밀번호 표시").click()
    button(page, "이메일 다시 입력").click()
    expect(password).to_have_count(0)
    expect(confirm).to_have_count(0)


def settings(page, handlers):
    login(page, "/settings/password")
    exercise(page, "현재 비밀번호", "current-password")
    exercise(page, "새 비밀번호", "new-password")
    button(page, "새 비밀번호 표시").press("Enter")
    field(page, "현재 비밀번호").focus()
    expect(field(page, "새 비밀번호")).to_have_attribute("type", "password")


def google_link(page, handlers):
    login(page, "/settings/google")
    exercise(page, "현재 비밀번호", "current-password")
    expect(page.locator("iframe")).to_have_count(0)


run(sign_in, sign_up, reset_password, settings, google_link)
