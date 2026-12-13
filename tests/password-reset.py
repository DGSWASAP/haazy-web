"""Run after npm run build:vercel. All browser traffic is served from fixtures."""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".vercel/output"
BASE = "http://127.0.0.1:4468"
RESET = "/login/reset-password"
API = "/auth/user/password-reset/"
EMAIL = "reset-fixture@dgsw.hs.kr"
CODE = "0123456789abcdef" * 2
PASSWORD = "Fixture-only-123!"
NOTICE = "코드를 요청했습니다. 가입된 학교 이메일이면 재설정 코드를 보냅니다. 가장 최근 코드의 유효 시간은 발급 후 10분입니다."


def scenario(browser, width):
    context = browser.new_context(viewport={"width": width, "height": 850}, service_workers="block")
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE)
    pending, calls, external, logs, urls = [], [], [], [], []
    responses = json.loads((ROOT / "demo/responses.json").read_text())
    routes = json.loads((OUTPUT / "config.json").read_text())["routes"]
    headers = next(r["headers"] for r in routes if "Content-Security-Policy" in r.get("headers", {}))

    def respond(route):
        req = route.request
        urls.append(req.url)
        url = urlsplit(req.url)
        if (url.scheme, url.netloc) != ("http", urlsplit(BASE).netloc):
            external.append(url.hostname)
            return route.abort()
        if url.path.startswith(API):
            assert req.method == "POST" and not url.query and "authorization" not in req.headers
            calls.append((url.path, req.post_data_json))
            pending.append(route)
            return
        if url.path == "/auth/user/login":
            assert req.post_data_json == {"email": EMAIL, "password": PASSWORD}
            return route.fulfill(json={"accessToken": "fixture-session"})
        if req.resource_type == "document":
            return route.fulfill(path=OUTPUT / "static/index.html", content_type="text/html", headers=headers)
        if req.resource_type == "fetch":
            key = url.path + ("?" + url.query if url.query else "")
            return route.fulfill(json=responses.get(key, {}).get("json", {}) if url.path != "/auth/user/google-config" else {})
        return route.fulfill(path=OUTPUT / "static" / url.path.lstrip("/"),
                             content_type=mimetypes.guess_type(url.path)[0])

    context.route("**/*", respond)
    context.route_web_socket("**/*", lambda ws: ws.close())
    page = context.new_page()
    page.on("console", lambda msg: logs.append(msg.text))
    page.clock.install()
    page.goto(BASE + "/login")
    page.get_by_role("link", name="비밀번호 찾기").click()
    expect(page).to_have_url(BASE + RESET)
    address = page.get_by_label("학교 이메일")
    send = page.get_by_role("button", name="재설정 코드 요청")
    status = page.get_by_role("status")
    alert = page.get_by_role("alert")
    code = page.get_by_label("재설정 코드", exact=True)
    password = page.get_by_label("새 비밀번호", exact=True)
    repeat = page.get_by_label("새 비밀번호 확인")
    change = page.get_by_role("button", name="비밀번호 변경", exact=True)
    resend = page.get_by_role("button", name="코드 다시 보내기")
    back = page.get_by_role("link", name="로그인으로 돌아가기")

    def post(button, action, body):
        count = len(calls)
        with page.expect_request(BASE + API + action):
            button.click()
        expect(page.locator("button[type=submit]")).to_be_disabled()
        page.locator("form").evaluate("f => f.requestSubmit()")
        assert len(calls) == count + 1 and calls[-1] == (API + action, body)
        return pending.pop()

    def check_secrets():
        saved = page.evaluate("JSON.stringify([localStorage, sessionStorage, history.state])")
        for secret in (CODE, CODE.upper(), PASSWORD):
            assert all(secret not in item for item in [saved, *urls, *logs])
        assert not external

    def check_width():
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    check_width()
    address.fill("fixture@example.test")
    send.click()
    expect(alert).to_contain_text("@dgsw.hs.kr")
    assert not calls

    # A late response from the previous screen must not advance a fresh form.
    address.fill(EMAIL)
    abandoned = post(send, "send", {"email": EMAIL})
    back.click()
    page.get_by_role("link", name="비밀번호 찾기").click()
    abandoned.fulfill(status=202, body="")
    expect(address).to_have_value("")
    expect(code).to_have_count(0)

    # Unknown recipients receive the same accepted screen. Leaving discards inputs.
    unknown = "unlisted-fixture@dgsw.hs.kr"
    address.fill(unknown)
    post(send, "send", {"email": unknown}).fulfill(status=202, body="")
    expect(status).to_have_text(NOTICE)
    expect(code).to_be_focused()
    page.keyboard.type(CODE)
    expect(code).to_have_value(CODE)
    password.fill(PASSWORD)
    back.click()
    page.go_back()
    expect(address).to_have_value("")
    expect(code).to_have_count(0)

    # Correct a typo without leaving recovery. Keep the cooldown and clear the old code.
    address.fill(unknown)
    post(send, "send", {"email": unknown}).fulfill(status=202, body="")
    expect(page.get_by_text(unknown, exact=False)).to_be_visible()
    code.fill(CODE)
    password.fill(PASSWORD)
    page.get_by_role("button", name="이메일 다시 입력").press("Enter")
    expect(address).to_be_focused()
    expect(address).to_have_value(unknown)
    expect(password).to_have_count(0)
    expect(code).to_have_count(0)
    expect(send).to_be_disabled()
    page.clock.fast_forward(60000)
    expect(send).to_be_enabled()
    address.fill(EMAIL.upper())
    for http_status in [503, 429]:
        post(send, "send", {"email": EMAIL}).fulfill(status=http_status, json={"message": "private fixture detail"})
        expect(alert).to_contain_text("다시 시도")
        expect(alert).not_to_contain_text("private")
    post(send, "send", {"email": EMAIL}).abort()
    expect(alert).to_contain_text("연결 상태")
    post(send, "send", {"email": EMAIL}).fulfill(status=202, body="")
    expect(status).to_have_text(NOTICE)
    expect(page.get_by_text(EMAIL, exact=False)).to_be_visible()
    expect(code).to_have_value("")
    expect(password).to_have_value("")
    expect(resend).to_be_disabled()
    check_width()
    page.clock.fast_forward(59000)
    expect(resend).to_be_disabled()
    page.clock.fast_forward(1000)
    expect(resend).to_be_enabled()
    code.fill(CODE)
    post(resend, "send", {"email": EMAIL}).fulfill(status=202, body="")
    expect(status).to_contain_text("재전송을 요청했습니다.")
    expect(code).to_have_value("")
    expect(resend).to_be_disabled()

    count = len(calls)
    code.fill("123456")
    password.fill(PASSWORD)
    repeat.fill(PASSWORD)
    change.click()
    expect(alert).to_contain_text("32자리")
    page.evaluate("(s) => navigator.clipboard.writeText(s)", CODE.upper())
    code.press("Control+a")
    code.press("Control+v")
    expect(code).to_have_value(CODE.upper())
    repeat.fill("different")
    change.click()
    expect(alert).to_contain_text("서로 다릅니다")
    assert len(calls) == count
    repeat.fill(PASSWORD)
    confirm = {"email": EMAIL, "code": CODE, "newPassword": PASSWORD}
    post(change, "confirm", confirm).fulfill(status=400, json={"code": "INVALID_PASSWORD_RESET_CODE"})
    expect(alert).to_contain_text("만료")
    post(change, "confirm", confirm).fulfill(status=204)
    expect(status).to_contain_text("새 비밀번호로 로그인")
    expect(page.locator("input")).to_have_count(0)
    check_secrets()
    back.click()
    page.get_by_label("학교 이메일").fill(EMAIL)
    page.get_by_label("비밀번호", exact=True).fill(PASSWORD)
    page.get_by_role("button", name="로그인", exact=True).click()
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    check_secrets()
    context.close()
    print(f"PASS {width}px reset, anonymous responses, retry, cooldown, clipboard, cleanup and email login")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    for width in (320, 390, 1440):
        scenario(browser, width)
    browser.close()
