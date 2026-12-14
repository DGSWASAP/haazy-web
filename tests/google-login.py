"""Run after npm run build and npm run preview -- --port 4174 --strictPort.

Uses Python Playwright and Chromium. Google and API requests are intercepted.
"""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

HOST = "127.0.0.1:" + os.getenv("HAAZY_GOOGLE_TEST_PORT", "4174")
BASE = "http://" + HOST
CONFIG = BASE + "/auth/user/google-config"
GOOGLE_LOGIN = BASE + "/auth/user/google-login"
EMAIL_LOGIN = BASE + "/auth/user/login"
GOOGLE_LINK = BASE + "/api/users/me/social/google"
SDK = "https://accounts.google.com/gsi/client"
CLIENT_ID = "browser-test.apps.googleusercontent.com"
CREDENTIAL = "mock-google-id-token"
RESPONSES = json.loads((Path(__file__).resolve().parents[1] / "demo/responses.json").read_text())

MOCK_SDK = f"""
  window.mockGoogle = {{ initialized: 0, rendered: 0, clicks: 0, defer: false }};
  window.google = {{ accounts: {{ id: {{
    initialize(options) {{
      if (options.client_id !== {json.dumps(CLIENT_ID)} || options.auto_select) {{
        throw Error('Unexpected Google configuration');
      }}
      mockGoogle.initialized++;
      mockGoogle.respond = (state) => options.callback({{ state, credential: {json.dumps(CREDENTIAL)} }});
    }},
    renderButton(node, options) {{
      mockGoogle.rendered++;
      const frame = document.createElement('iframe');
      frame.dataset.googleSdk = '';
      frame.title = '모의 Google 로그인';
      frame.width = options.width;
      frame.height = '44';
      frame.style.border = '0';
      frame.src = 'https://accounts.google.com/gsi/button?state=' + encodeURIComponent(options.state);
      node.append(frame);
    }},
    prompt() {{ throw Error('One Tap must not be called'); }},
  }} }} }};
  window.addEventListener('message', event => {{
    if (event.origin !== 'https://accounts.google.com' || event.data.type !== 'mock-click') return;
    mockGoogle.clicks++;
    mockGoogle.clickedState = event.data.state;
    if (!mockGoogle.defer) mockGoogle.respond(event.data.state);
  }});
"""


def page_context(browser):
    context = browser.new_context(locale="ko-KR", service_workers="block")

    def local_only(route):
        url = urlsplit(route.request.url)
        if url.scheme != "http" or url.netloc != HOST or route.request.method != "GET":
            return route.abort()
        if route.request.resource_type == "fetch":
            path = url.path + ("?" + url.query if url.query else "")
            return route.fulfill(json=RESPONSES.get(path, {}).get("json", {}))
        return route.continue_()

    context.route("**/*", local_only)
    page = context.new_page()
    page.route(CONFIG, lambda route: route.fulfill(json={"clientId": CLIENT_ID}))
    page.route(SDK, fulfill_sdk)
    page.route("https://accounts.google.com/gsi/button?*", lambda route: route.fulfill(
        content_type="text/html; charset=utf-8", body=f"""
        <button data-google-sdk>Google 계정으로 계속</button>
        <script>document.querySelector('button').onclick = () => parent.postMessage(
          {{ type: 'mock-click', state: new URLSearchParams(location.search).get('state') }},
          {json.dumps(BASE)});</script>"""))
    return context, page


def fulfill_sdk(route):
    route.fulfill(content_type="application/javascript", body=MOCK_SDK)


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def google_button(page):
    return page.frame_locator("iframe[data-google-sdk]").get_by_role("button", name="Google 계정으로 계속")


def login_once(browser):
    context, page = page_context(browser)
    page.route(GOOGLE_LOGIN, lambda route: route.fulfill(json={"accessToken": "mock-google-session"}))
    page.set_viewport_size({"width": 1440, "height": 960})
    page.goto(BASE + "/login")

    # The only Google button is already rendered by the SDK, before any click.
    google = google_button(page)
    expect(google).to_have_attribute("data-google-sdk", "")
    expect(page.locator("iframe[data-google-sdk]")).to_have_count(1)
    assert page.evaluate("mockGoogle.clicks") == 0

    for width, height in [(1440, 960), (768, 800), (390, 844), (320, 568)]:
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_function("""() => {
            const button = document.querySelector('[data-google-sdk]');
            const form = document.querySelector('.authform');
            return button && Math.abs(button.getBoundingClientRect().width - form.clientWidth) < 1;
        }""")
        expect(google).to_be_in_viewport()
        expect(google).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    with page.expect_request(GOOGLE_LOGIN) as request:
        google.click()
    assert request.value.method == "POST"
    assert request.value.post_data_json == {"googleIdToken": CREDENTIAL}
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    assert page.evaluate("mockGoogle.clicks") == 1
    context.close()
    print("PASS initial official button, one click through callback, 1440/768/390/320px", flush=True)


def unlinked_account(browser):
    context, page = page_context(browser)
    page.set_viewport_size({"width": 320, "height": 568})
    responses = iter([
        (404, "GOOGLE_ACCOUNT_NOT_REGISTERED", "가입된 이메일이 아닙니다. 먼저 회원가입을 해주세요."),
        (404, "OTHER", "다른 오류입니다."),
        (503, "GOOGLE_ACCOUNT_NOT_REGISTERED", "잠시 후 다시 시도해주세요."),
    ])

    def reject(route):
        status, code, message = next(responses)
        route.fulfill(status=status, json={"code": code, "message": message})

    page.route(GOOGLE_LOGIN, reject)
    page.route(EMAIL_LOGIN, lambda r: r.fulfill(json={"accessToken": "mock-email-session"}))
    page.goto(BASE + "/login")
    google_button(page).click()
    alert = page.locator(".google-signin [role=alert]")
    expect(alert).to_contain_text("학교 이메일로 로그인한 뒤 설정 → Google 계정 연결")
    expect(alert).to_contain_text("회원가입")
    expect(page.get_by_role("link", name="회원가입", exact=True)).to_have_attribute("href", "/signup")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    for message in ["다른 오류입니다.", "잠시 후 다시 시도해주세요."]:
        google_button(page).click()
        expect(alert).to_have_text(message)
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    button(page, "로그인").click()
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    button(page, "메뉴 열기").click()
    page.get_by_role("link", name="설정", exact=True).click()
    page.get_by_role("link", name="Google 계정 연결").click()
    expect(page.get_by_label("현재 비밀번호")).to_be_visible()
    context.close()
    print("PASS unlinked Google account, signup link, email login and settings", flush=True)


def setup_retries(browser):
    context, page = page_context(browser)
    config_attempts = iter(["missing", "offline", "available", "available"])
    sdk_requests = []

    def config(route):
        attempt = next(config_attempts)
        if attempt == "offline":
            route.abort("internetdisconnected")
        else:
            route.fulfill(json={"clientId": CLIENT_ID if attempt == "available" else None})

    def sdk(route):
        sdk_requests.append(route.request)
        if len(sdk_requests) == 1:
            route.abort()
        else:
            fulfill_sdk(route)

    page.route(CONFIG, config)
    page.route(SDK, sdk)
    page.goto(BASE + "/login")
    retry = button(page, "다시 시도")
    alert = page.get_by_role("alert")
    for message in [
        "Google 연결이 설정되지 않았습니다.",
        "서버에 연결할 수 없습니다. 네트워크를 확인해주세요.",
        "Google 인증 화면을 열 수 없습니다.",
    ]:
        expect(alert).to_have_text(message)
        expect(page.locator("iframe[data-google-sdk]")).to_have_count(0)
        expect(button(page, "로그인")).to_be_enabled()
        assert len(sdk_requests) == int(message == "Google 인증 화면을 열 수 없습니다.")
        retry.click()

    expect(google_button(page)).to_have_attribute("data-google-sdk", "")
    expect(alert).to_have_count(0)
    expect(retry).to_have_count(0)
    assert len(sdk_requests) == 2
    expect(page.locator(f'script[src="{SDK}"]')).to_have_count(1)
    context.close()
    print("PASS missing config, network error and SDK load failure recover on retry", flush=True)


def frame_recovery(browser):
    context, page = page_context(browser)
    page.clock.install()
    posts = []
    page.on("request", lambda r: posts.append(r) if r.url == GOOGLE_LOGIN else None)
    page.route(GOOGLE_LOGIN, lambda r: r.fulfill(json={"accessToken": "mock-google-session"}))
    page.goto(BASE + "/login")
    frame = page.locator("iframe[data-google-sdk]")
    help_link = page.locator(".google-signin-help summary")
    status = page.get_by_role("status")
    expect(help_link).to_be_visible()

    # GIS may set these independently, even after the frame's load event.
    for prop, value in [("width", "0px"), ("visibility", "hidden"), ("opacity", "0")]:
        frame.evaluate("(f, pair) => f.style.setProperty(...pair)", [prop, value])
        expect(status).to_be_visible()
        expect(page.locator(".google-signin-mount")).to_have_attribute("inert", "")
        frame.evaluate("(f, prop) => f.style.removeProperty(prop)", prop)
        expect(help_link).to_be_visible()

    # No credential callback is sent when the synthetic chooser is dismissed.
    page.evaluate("mockGoogle.defer = true")
    google_button(page).click()
    page.wait_for_function("mockGoogle.clicks === 1")
    expect(help_link).to_be_visible()
    assert not posts

    # A removed frame should not leave a permanently blank login surface.
    frame.evaluate("f => f.remove()")
    expect(status).to_be_visible()
    page.clock.fast_forward(16000)
    expect(page.get_by_role("alert")).to_have_text("Google 버튼을 표시할 수 없습니다.")
    expect(page.get_by_text("위의 이메일과 비밀번호로 로그인할 수 있습니다.")).to_be_visible()

    # Even a failed cross-origin response can have normal geometry and emit load.
    pattern = "https://accounts.google.com/gsi/button?*"
    def blank(route):
        route.fulfill(status=403, content_type="text/html", body="<html></html>")
    page.route(pattern, blank)
    button(page, "다시 시도").click()
    expect(help_link).to_be_visible()
    help_link.focus()
    help_link.press("Enter")
    expect(page.get_by_text("위의 이메일과 비밀번호로 로그인할 수 있습니다.")).to_be_visible()
    assert not posts
    page.unroute(pattern, blank)
    button(page, "다시 시도").click()
    expect(google_button(page)).to_be_visible()
    page.evaluate("mockGoogle.defer = false")
    google_button(page).click()
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    assert len(posts) == 1
    context.close()
    print("PASS zero/hidden/removed frame, cancel, blank response, keyboard retry and sign-in", flush=True)


def navigation_and_email(browser):
    context, page = page_context(browser)
    pending_sdk = []
    page.route(SDK, lambda route: pending_sdk.append(route))
    google_posts = []
    page.on("request", lambda request: google_posts.append(request) if request.url == GOOGLE_LOGIN else None)
    page.route(EMAIL_LOGIN, lambda route: route.fulfill(json={"accessToken": "mock-email-session"}))
    page.route(GOOGLE_LINK, lambda route: route.fulfill(status=204))

    with page.expect_request(SDK):
        page.goto(BASE + "/login", wait_until="domcontentloaded")
    expect(page.get_by_role("status")).to_have_text("Google 로그인 준비 중…")
    page.get_by_role("link", name="회원가입", exact=True).click()
    expect(page.get_by_role("heading", name="Create your account.")).to_be_visible()
    assert len(pending_sdk) == 1
    fulfill_sdk(pending_sdk[0])
    page.wait_for_function("window.mockGoogle !== undefined")
    assert page.evaluate("mockGoogle.rendered") == 0
    assert page.evaluate("mockGoogle.initialized") == 0

    page.get_by_role("link", name="로그인으로 돌아가기").click()
    expect(google_button(page)).to_be_visible()
    page.evaluate("mockGoogle.defer = true")
    google_button(page).click()
    page.get_by_role("link", name="회원가입", exact=True).click()
    page.get_by_role("link", name="로그인으로 돌아가기").click()
    expect(google_button(page)).to_be_visible()
    page.evaluate("mockGoogle.respond(mockGoogle.clickedState)")
    assert page.evaluate("mockGoogle.initialized") == 1

    # Hold config on the next mount and submit email while Google is loading.
    pending_config = []
    page.route(CONFIG, lambda route: pending_config.append(route))
    page.get_by_role("link", name="회원가입", exact=True).click()
    with page.expect_request(CONFIG):
        page.get_by_role("link", name="로그인으로 돌아가기").click()
    expect(page.get_by_role("status")).to_have_text("Google 로그인 준비 중…")
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    with page.expect_request(EMAIL_LOGIN) as request:
        button(page, "로그인").click()
    assert request.value.post_data_json == {"email": "demo@dgsw.hs.kr", "password": "demo-only"}
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    assert not google_posts

    pending_config[0].abort()
    page.unroute(CONFIG)
    config_requests = []

    def account_config(route):
        config_requests.append(route.request)
        route.fulfill(json={"clientId": CLIENT_ID})

    page.route(CONFIG, account_config)
    page.evaluate("""() => {
        history.pushState({}, '', '/settings/google');
        dispatchEvent(new PopStateEvent('popstate'));
    }""")
    password = page.get_by_label("현재 비밀번호")
    expect(password).to_be_visible()
    expect(page.locator("iframe[data-google-sdk]")).to_have_count(0)
    assert not config_requests
    password.fill("old-password")
    expect(google_button(page)).to_be_visible()
    password.fill("updated-password")
    page.evaluate("mockGoogle.defer = false")
    with page.expect_request(GOOGLE_LINK) as request:
        google_button(page).click()
    assert request.value.post_data_json == {
        "currentPassword": "updated-password",
        "googleIdToken": CREDENTIAL,
    }
    expect(password).to_have_value("")
    expect(page.locator("iframe[data-google-sdk]")).to_have_count(0)
    assert len(pending_sdk) == 1
    assert page.evaluate("mockGoogle.initialized") == 1
    assert not google_posts
    context.close()
    print("PASS stale SDK and credential results, email during setup, account linking", flush=True)


def pending_credential(browser):
    context, page = page_context(browser)
    page.set_viewport_size({"width": 320, "height": 568})
    logins, links = [], []
    page.route(GOOGLE_LOGIN, lambda r: logins.append(r))
    page.route(GOOGLE_LINK, lambda r: links.append(r))
    page.goto(BASE + "/settings/google")
    help_link = page.locator(".google-signin-help summary")
    help_link.click()
    retry = button(page, "다시 시도")
    with page.expect_request(GOOGLE_LOGIN):
        google_button(page).click()
    expect(retry).to_be_disabled()
    logins.pop().fulfill(json={"accessToken": "mock-google-session"})
    password = page.get_by_label("현재 비밀번호")
    password.fill("synthetic-password")
    help_link.click()
    with page.expect_request(GOOGLE_LINK):
        google_button(page).click()
    expect(retry).to_be_disabled()
    expect(password).not_to_be_editable()
    links.pop().fulfill(status=503, json={})
    expect(page.locator(".google-signin [role=alert]")).to_be_visible()
    expect(password).to_be_editable()
    expect(retry).to_be_enabled()
    retry.click()
    with page.expect_request(GOOGLE_LINK):
        google_button(page).click()
    links.pop().fulfill(status=204)
    expect(password).to_have_value("")
    expect(page.get_by_role("button", name="Google 계정을 연결했어요.")).to_be_visible()
    assert not logins and not links
    context.close()
    print("PASS pending Google login and linking, retry after a failed link", flush=True)


def overlapping_login(browser):
    context, page = page_context(browser)
    emails = []
    page.route(EMAIL_LOGIN, lambda route: emails.append(route))
    page.route(GOOGLE_LOGIN, lambda route: route.fulfill(status=401, json={}))
    page.goto(BASE + "/login")
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    with page.expect_request(EMAIL_LOGIN):
        button(page, "로그인").click()
    google_button(page).click()
    expect(page.locator(".google-signin [role=alert]")).to_be_visible()
    emails.pop().fulfill(json={"accessToken": "mock-older-login"})
    expect(button(page, "로그인")).to_be_enabled()
    assert page.evaluate("sessionStorage.getItem('haazy.web.session.v1')") is None
    page.route(EMAIL_LOGIN, lambda route: route.fulfill(json={"accessToken": "mock-latest-login"}))
    button(page, "로그인").click()
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    context.close()
    print("PASS overlapping email and Google attempts, followed by successful retry", flush=True)


def leaving_email_login(browser):
    context, page = page_context(browser)
    pending = []
    page.route(EMAIL_LOGIN, lambda route: pending.append(route))
    page.route(GOOGLE_LOGIN, lambda route: route.fulfill(json={"accessToken": "mock-next-account"}))
    page.goto(BASE + "/login")
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    with page.expect_request(EMAIL_LOGIN):
        button(page, "로그인").click()
    with page.expect_event("requestfailed", predicate=lambda request: request.url == EMAIL_LOGIN):
        page.get_by_role("link", name="회원가입", exact=True).click()
        pending.pop().fulfill(json={"accessToken": "mock-abandoned-login"})
    expect(page.get_by_role("heading", name="Create your account.")).to_be_visible()
    assert page.evaluate("sessionStorage.getItem('haazy.web.session.v1')") is None
    page.get_by_role("link", name="로그인으로 돌아가기").click()
    google_button(page).click()
    expect(page.get_by_role("heading", name="홈", exact=True)).to_be_visible()
    assert page.evaluate("JSON.parse(sessionStorage.getItem('haazy.web.session.v1')).accessToken") == "mock-next-account"
    context.close()
    print("PASS leaving a pending email login cancels it and the next account can sign in", flush=True)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    overlapping_login(browser)
    pending_credential(browser)
    leaving_email_login(browser)
    login_once(browser)
    unlinked_account(browser)
    setup_retries(browser)
    navigation_and_email(browser)
    frame_recovery(browser)
    browser.close()
