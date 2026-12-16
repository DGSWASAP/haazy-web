"""Password recovery loads on explicit navigation and leaves login usable."""
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, button, field, run

CHUNK = re.compile(r"/assets/passwordReset-[^/]+\.js$")
RESET = BASE + "/login/reset-password"


def enter(page, handlers):
    pending = []
    page.route(CHUNK, lambda route: pending.append(route))
    page.goto(BASE + "/login")
    recovery = page.get_by_role("link", name="비밀번호 찾기")
    recovery.focus()
    recovery.hover()
    assert not pending
    with page.expect_request(CHUNK):
        page.keyboard.press("Enter")
    expect(page).to_have_url(RESET)
    expect(page.get_by_role("status")).to_contain_text("불러오는 중")
    expect(page.get_by_role("main")).to_be_focused()
    assert len(pending) == 1
    return pending


def return_early(page, handlers):
    pending = enter(page, handlers)
    page.keyboard.press("Tab")
    back = page.get_by_role("link", name="로그인으로 돌아가기")
    expect(back).to_be_focused()
    page.keyboard.press("Enter")
    expect(page).to_have_url(BASE + "/login")
    field(page, "학교 이메일").fill("login@example.invalid")
    with page.expect_response(CHUNK):
        pending[0].fallback()
    expect(button(page, "로그인")).to_be_visible()
    expect(field(page, "학교 이메일")).to_have_value("login@example.invalid")
    page.go_back()
    expect(page).to_have_url(RESET)
    expect(button(page, "재설정 코드 요청")).to_be_visible()
    expect(field(page, "학교 이메일")).to_have_value("")
    assert len(pending) == 1


def reload_after_error(page, handlers):
    chunk = enter(page, handlers)[0]
    chunk.fulfill(status=404, body="missing")
    expect(page.get_by_role("alert")).to_contain_text("화면을 불러오지 못했습니다")
    expect(page.get_by_role("link", name="로그인으로 돌아가기")).to_be_visible()
    page.unroute(CHUNK)
    button(page, "페이지 새로고침").press("Enter")
    expect(button(page, "재설정 코드 요청")).to_be_visible()
    expect(page).to_have_url(RESET)
    expect(page.get_by_role("main")).to_be_focused()
    page.keyboard.press("Tab")
    expect(field(page, "학교 이메일")).to_be_focused()


def login_no_recovery(page, handlers):
    visited = []
    page.on("request", lambda request: visited.append(urlsplit(request.url).path))
    page.goto(BASE + "/login")
    page.get_by_role("link", name="회원가입", exact=True).click()
    expect(button(page, "인증번호 보내기")).to_be_visible()
    page.get_by_role("link", name="로그인으로 돌아가기").click()
    expect(button(page, "로그인")).to_be_visible()
    assert not any(CHUNK.search(path) for path in visited)


run(return_early, reload_after_error, login_no_recovery)
