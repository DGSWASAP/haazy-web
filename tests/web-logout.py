"""Browser coverage for web logout with loopback-only synthetic responses."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + os.getenv("HAAZY_LOGOUT_TEST_PORT", "4370")
DEMO = Path(__file__).resolve().parents[1] / "demo"
RECORDS = json.loads((DEMO / "responses.json").read_text())
CURRENT = "/auth/user/logout/current"
TOKEN_LOGOUT = "/auth/user/logout"
WARNING = "이 브라우저에서는 로그아웃했지만 서버 세션 종료를 확인하지 못했습니다."


def fixture(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    pending, calls = [], []

    def mock(route):
        request = route.request
        if not request.url.startswith(BASE + "/"):
            return route.abort()
        if request.resource_type != "fetch":
            return route.continue_()
        key = request.url.removeprefix(BASE)
        token = request.headers.get("authorization")
        if key == "/auth/user/login":
            name = request.post_data_json["email"].split("@")[0]
            assert name in ("a", "b")
            return route.fulfill(json={
                "accessToken": f"synthetic-access-{name}", "expiresIn": 600,
                "refreshToken": f"synthetic-refresh-{name}",
            })
        if key == "/auth/user/google-config":
            return route.fulfill(json={"clientId": None})
        if key in (CURRENT, TOKEN_LOGOUT):
            calls.append((key, token, request.post_data))
            pending.append(route)
            return
        if token not in ("Bearer synthetic-access-a", "Bearer synthetic-access-b"):
            return route.fulfill(status=401, json={"message": "합성 로그인이 필요합니다."})
        record = RECORDS.get(key, {})
        if key == "/api/users/me":
            return route.fulfill(json={**record["json"], "nickname": "합성 " + token[-1]})
        if "media" in record:
            return route.fulfill(path=DEMO / "media" / record["media"], content_type=record["type"])
        return route.fulfill(json=record.get("json", {}))

    ctx.route("**/*", mock)
    page = ctx.new_page()
    page.goto(BASE + "/login")
    return ctx, page, pending, calls


def login(page, name):
    page.get_by_label("학교 이메일").fill(f"{name}@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("synthetic-password")
    page.get_by_role("button", name="로그인", exact=True).click()
    expect(page.get_by_role("link", name=f"합성 {name} 마이페이지")).to_be_visible()


def reload_session(page):
    assert page.evaluate("""() => {
        const record = JSON.parse(sessionStorage.getItem("haazy.web.session.v1"));
        return Object.keys(record).sort().join(",") === "accessToken,expiresAt";
    }""")
    page.reload()
    expect(page.get_by_role("link", name="합성 a 마이페이지")).to_be_visible()


def logout(page, path):
    page.get_by_role("button", name="메뉴 열기").click()
    button = page.get_by_role("button", name="로그아웃", exact=True)
    with page.expect_request(BASE + path):
        button.evaluate("(button) => { button.click(); button.click(); }")
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    expect(page.locator(".shell")).to_have_count(0)
    assert page.evaluate("sessionStorage.getItem('haazy.web.session.v1')") is None


def confirmation(page, pending, path, status):
    with page.expect_response(lambda response: response.url == BASE + path and response.status == status):
        route = pending.pop()
        if status == 204:
            route.fulfill(status=204)
        else:
            route.fulfill(status=status, json={"message": "합성 서버 응답 오류"})


def history_restore(browser, action):
    ctx, page, pending, calls = fixture(browser)
    login(page, "a")
    page.get_by_role("link", name="합성 a 마이페이지").click()
    page.get_by_role("link", name="프로필 수정", exact=True).click()
    nickname = page.get_by_label("닉네임", exact=True)
    expect(nickname).to_have_value("합성 a")
    nickname.fill("작성 중")
    observe = "addEventListener('pageshow', event => { window.restoredFromCache = event.persisted; })"
    page.evaluate(observe)
    page.add_init_script(observe)
    # A separate document in the same tab can change its login.
    page.goto(BASE + "/settings", wait_until="networkidle")
    expect(page.get_by_role("heading", name="설정", exact=True)).to_be_visible()
    if action != "stay":
        logout(page, CURRENT)
        confirmation(page, pending, CURRENT, 204)
        if action == "switch":
            login(page, "b")
    page.evaluate("history.back()")
    page.wait_for_url(BASE + "/me/edit", wait_until="commit")
    page.wait_for_function("window.restoredFromCache !== undefined")
    cached = page.evaluate("window.restoredFromCache")
    if action == "logout":
        expect(page.get_by_label("학교 이메일")).to_be_visible()
        expect(page.locator(".shell")).to_have_count(0)
    elif action == "switch":
        expect(page.get_by_role("link", name="합성 b 마이페이지")).to_be_visible()
        expect(nickname).to_have_value("합성 b")
        logout(page, CURRENT)
        confirmation(page, pending, CURRENT, 204)
        assert calls[-1] == (CURRENT, "Bearer synthetic-access-b", None)
    else:
        expect(nickname).to_have_value("작성 중" if cached else "합성 a")
        logout(page, TOKEN_LOGOUT if cached else CURRENT)
        confirmation(page, pending, TOKEN_LOGOUT if cached else CURRENT, 204)
    ctx.close()
    print(f"PASS browser history {action}, restored from cache: {cached}")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"),
        ignore_default_args=["--disable-back-forward-cache"],
    )

    ctx, page, pending, calls = fixture(browser)
    login(page, "a")
    reload_session(page)
    logout(page, CURRENT)
    confirmation(page, pending, CURRENT, 204)
    assert calls == [(CURRENT, "Bearer synthetic-access-a", None)]
    expect(page.get_by_text(WARNING)).to_have_count(0)
    ctx.close()
    print("PASS reload, one request for two clicks, immediate local clear, and authenticated logout")

    ctx, page, pending, calls = fixture(browser)
    login(page, "a")
    logout(page, TOKEN_LOGOUT)
    confirmation(page, pending, TOKEN_LOGOUT, 204)
    path, token, body = calls[0]
    assert path == TOKEN_LOGOUT and token is None and json.loads(body) == {"refreshToken": "synthetic-refresh-a"}
    assert len(calls) == 1
    ctx.close()
    print("PASS refresh-token logout remains compatible without reload")

    ctx, page, pending, calls = fixture(browser)
    login(page, "a")
    reload_session(page)
    logout(page, CURRENT)
    confirmation(page, pending, CURRENT, 503)
    expect(page.get_by_role("alert").filter(has_text=WARNING)).to_be_visible()
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    assert len(calls) == 1
    ctx.close()
    print("PASS server failure reports unconfirmed revocation on the signed-out screen")

    ctx, page, pending, calls = fixture(browser)
    login(page, "a")
    reload_session(page)
    logout(page, CURRENT)
    login(page, "b")
    confirmation(page, pending, CURRENT, 401)
    expect(page.get_by_role("link", name="합성 b 마이페이지")).to_be_visible()
    assert page.evaluate("JSON.parse(sessionStorage.getItem('haazy.web.session.v1')).accessToken") == "synthetic-access-b"
    assert calls == [(CURRENT, "Bearer synthetic-access-a", None)]
    expect(page.get_by_text(WARNING)).to_have_count(0)
    ctx.close()
    print("PASS a late logout failure leaves the new account and its UI intact")

    for action in ("stay", "logout", "switch"):
        history_restore(browser, action)
    browser.close()
