"""From the regular login UI, check local relay traffic against the synthetic server."""
from os import getenv
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from isolated_ui import require_test_listener

base = "http://127.0.0.1:3000"
require_test_listener(base)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=getenv("CHROMIUM_BIN", "/usr/bin/chromium"),args=["--no-sandbox"])
    page = browser.new_page(locale="ko-KR")
    unexpected=[]
    def guard(route):
        if urlsplit(route.request.url).netloc == "127.0.0.1:3000":
            route.continue_()
        else:
            unexpected.append(urlsplit(route.request.url).hostname)
            route.abort()
    page.route("**/*",guard)
    page.goto(base+"/login")
    expect(page.get_by_text("실제 학교 계정을 사용하세요.",exact=True)).to_be_visible()
    expect(page.get_by_text("서버 연동")).to_have_count(0)
    expect(page.locator(".demologin")).to_have_count(0)
    assert page.evaluate("async()=> (await fetch('/api/users/me',{credentials:'omit'})).status")==401
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호",exact=True).fill("demo-only")
    with page.expect_response(lambda r:r.url == base+"/auth/user/login" and r.request.method=="POST") as login:
        page.get_by_role("button",name="로그인",exact=True).click()
    assert login.value.ok
    expect(page.locator(".offer").first).to_be_visible()
    expect(page.get_by_text("서버 연동")).to_have_count(0)
    with page.expect_response(lambda r:r.url == base+"/auth/user/logout" and r.request.method=="POST") as logout:
        page.get_by_role("button",name="로그아웃").click()
    assert logout.value.ok
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    assert not unexpected
    print("PASS 격리 연결모드 미인증 401 · 로그인", login.value.status, "· 로그아웃", logout.value.status, "· 브라우저 HTTP 전부 루프백")
    browser.close()
