"""Run after npm run build:vercel. No mail leaves the browser fixture."""
import secrets

from playwright.sync_api import expect

from isolated_web import BASE, button, field, run

SEND = "/auth/user/email-verification/send"
VERIFY = "/auth/user/email-verification/confirm"
ADDRESS = "retry-code@dgsw.hs.kr"
RESEND = "인증번호 다시 보내기"


def enter(page, handlers):
    sent = []

    def send(route):
        sent.append(route.request.post_data_json)
        route.fulfill(status=204)

    handlers["POST", SEND] = send
    page.clock.install()
    page.goto(BASE + "/login")
    page.get_by_role("link", name="회원가입", exact=True).click()
    field(page, "학교 이메일").fill(ADDRESS)
    button(page, "인증번호 보내기").press("Enter")
    expect(field(page, "인증번호")).to_be_focused()
    expect(button(page, RESEND)).to_be_disabled()
    assert sent == [{"email": ADDRESS}]
    return sent


def ready(page):
    page.clock.fast_forward(61000)
    expect(button(page, RESEND)).to_be_enabled()


def resend_and_confirm(page, handlers):
    sent = enter(page, handlers)
    field(page, "인증번호").fill("012345")
    page.clock.fast_forward(50000)
    expect(button(page, RESEND)).to_be_disabled()
    expect(page.get_by_role("timer")).to_contain_text("초")
    page.clock.fast_forward(11000)
    expect(button(page, RESEND)).to_be_enabled()
    button(page, RESEND).press("Enter")
    expect(field(page, "인증번호")).to_have_value("")
    expect(field(page, "인증번호")).to_be_focused()
    expect(button(page, RESEND)).to_be_disabled()
    assert sent == [{"email": ADDRESS}] * 2
    confirmations = []
    handlers["POST", VERIFY] = confirmations.append
    field(page, "인증번호").fill("000007")
    ready(page)
    with page.expect_request(BASE + VERIFY):
        field(page, "인증번호").press("Enter")
    expect(button(page, RESEND)).to_be_disabled()
    assert confirmations[0].request.post_data_json == {"email": ADDRESS, "code": "000007"}
    confirmations.pop().fulfill(json={"verificationToken": secrets.token_hex(16), "expiresIn": 900})
    expect(field(page, "이름")).to_be_focused()
    expect(button(page, RESEND)).to_have_count(0)


def change_address(page, handlers):
    sent = enter(page, handlers)
    other = "another-code@dgsw.hs.kr"
    for address in (ADDRESS, other, ADDRESS):
        field(page, "인증번호").fill("123456")
        button(page, "이메일 다시 입력").click()
        expect(field(page, "학교 이메일")).to_have_accessible_description(
            "1분 안에 같은 이메일로 다시 진행하면 기존 인증번호를 사용해요."
        )
        field(page, "학교 이메일").fill(address)
        button(page, "인증번호 보내기").click()
        expect(page.locator("#signup-code-email")).to_have_text(address)
        expect(field(page, "인증번호")).to_have_value("")
        expect(button(page, RESEND)).to_be_disabled()
    assert sent == [{"email": ADDRESS}, {"email": other}]
    ready(page)
    button(page, RESEND).click()
    expect(button(page, RESEND)).to_be_disabled()
    assert sent[-1] == {"email": ADDRESS} and len(sent) == 3


def recover(page, handlers):
    enter(page, handlers)
    field(page, "인증번호").fill("123456")
    ready(page)
    held = []
    handlers["POST", SEND] = held.append
    for status in (503, 429, 204):
        with page.expect_request(BASE + SEND):
            button(page, RESEND).click()
        expect(button(page, "인증하기")).to_be_disabled()
        expect(field(page, "인증번호")).to_be_disabled()
        expect(button(page, RESEND)).to_be_disabled()
        expect(page.get_by_role("status")).to_contain_text("보내고")
        assert len(held) == 1
        if status == 204:
            held.pop().fulfill(status=status)
            expect(field(page, "인증번호")).to_have_value("")
            expect(page.get_by_role("alert")).to_have_count(0)
            break
        held.pop().fulfill(status=status, json={"message": "발급 요청을 확인해 주세요."})
        expect(page.get_by_role("alert")).to_contain_text("발급 요청")
        expect(field(page, "인증번호")).to_have_value("123456")
        expect(button(page, "인증하기")).to_be_enabled()
        if status == 429:
            expect(button(page, RESEND)).to_be_disabled()
            button(page, "이메일 다시 입력").click()
            button(page, "인증번호 보내기").click()
            expect(button(page, RESEND)).to_be_disabled()
            ready(page)
        else:
            expect(button(page, RESEND)).to_be_enabled()


def leave_during_send(page, handlers):
    enter(page, handlers)
    ready(page)
    held = []
    handlers["POST", SEND] = held.append
    with page.expect_request(BASE + SEND):
        button(page, RESEND).click()
    button(page, "이메일 다시 입력").click()
    other = "fresh-code@dgsw.hs.kr"
    field(page, "학교 이메일").fill(other)
    handlers["POST", SEND] = lambda r: r.fulfill(status=204)
    button(page, "인증번호 보내기").click()
    field(page, "인증번호").fill("000001")
    held.pop().fulfill(status=204)
    expect(page.locator("#signup-code-email")).to_have_text(other)
    expect(field(page, "인증번호")).to_have_value("000001")
    expect(button(page, RESEND)).to_be_disabled()


run(resend_and_confirm, change_address, recover, leave_during_send)
