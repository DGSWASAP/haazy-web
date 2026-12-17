"""Load a direct destination's code during profile lookup, never its data."""
import re
from urllib.parse import urlsplit

from isolated_web import BASE, DEMO, PROFILE, button, expect, field, login, run

SCRIPTS = re.compile(r"/assets/(account|chat|boardList|boards|admin|explore)-[^/]+\.js$")
MEMBER = {**DEMO[PROFILE]["json"], "grade": "BRONZE"}


def capture(page, handlers):
    profile, reads, scripts = [], [], []
    handlers["GET", PROFILE] = profile.append

    def request(req):
        path = urlsplit(req.url).path
        if match := SCRIPTS.search(path):
            scripts.append(match.group(1))
        if req.resource_type in ("fetch", "xhr") and not path.startswith("/auth/") and path != "/version.json":
            reads.append(path)

    page.on("request", request)
    return profile, reads, scripts


def direct(path, module, selector):
    def enter(page, handlers):
        pending, reads, scripts = capture(page, handlers)
        with page.expect_response(re.compile(rf"/assets/{module}-[^/]+\.js$")):
            login(page, path)
        expect(page.locator("main[data-page]")).to_have_count(0)
        # Vite can place board components shared by both lists in explore.
        allowed = {module, "explore"} if module == "boardList" else {module}
        assert reads == [PROFILE] and set(scripts) <= allowed, (reads, scripts)
        pending.pop().fulfill(json=MEMBER)
        expect(page.locator(selector).first).to_be_visible()
        assert scripts.count(module) == 1 and reads.count(PROFILE) == 1

    enter.__name__ = "bookmark_" + module
    return enter


def retry_profile(page, handlers):
    pending, reads, scripts = capture(page, handlers)
    with page.expect_response(SCRIPTS):
        login(page, "/chats/5")
    pending.pop().fulfill(status=503, json={})
    expect(page.locator("main [role=alert]")).to_contain_text("회원 정보")
    assert reads == [PROFILE] and scripts == ["chat"]
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=MEMBER)
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    button(page, "다시 시도").press("Enter")
    expect(page.locator(".bubble")).to_have_count(3)
    assert scripts == ["chat"] and reads.count(PROFILE) == 2


def expired_session(page, handlers):
    pending, reads, scripts = capture(page, handlers)
    with page.expect_response(SCRIPTS):
        login(page, "/inbox")
    pending.pop().fulfill(status=401, json={})
    expect(field(page, "학교 이메일")).to_be_visible()
    assert reads == [PROFILE] and scripts == ["account"]


def broken_code(page, handlers):
    pending, reads, scripts = capture(page, handlers)
    page.route(SCRIPTS, lambda r: r.fulfill(status=404, body="Missing module"))
    with page.expect_response(SCRIPTS):
        login(page, "/chats")
    assert reads == [PROFILE]
    pending.pop().fulfill(json=MEMBER)
    expect(page.locator("main [role=alert]")).to_contain_text("화면을 불러오지 못했습니다.")
    assert not any("/rooms" in path for path in reads)
    # If this route has a stylesheet, Vite can attempt the missing module
    # via both modulepreload and import(). A fresh page must load it once.
    failed = len(scripts)
    assert scripts in (["chat"], ["chat", "chat"])
    page.unroute(SCRIPTS)
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=MEMBER)
    button(page, "페이지 새로고침").press("Enter")
    expect(page.locator(".roomrow").first).to_be_visible()
    assert scripts == ["chat"] * (failed + 1)


def ordinary_user(page, handlers):
    pending, reads, scripts = capture(page, handlers)
    with page.expect_request(BASE + PROFILE):
        login(page, "/admin")
    expect(page.get_by_role("status")).to_be_visible()
    pending.pop().fulfill(json=MEMBER)
    expect(page.get_by_role("heading", name="관리자 권한이 필요합니다.")).to_be_visible()
    assert scripts == [] and not any("/admin" in path for path in reads)


run(
    direct("/chats", "chat", ".roomrow"),
    direct("/me", "account", ".profilelayout"),
    direct("/community", "boardList", ".postrow"),
    direct("/community/6?source=list", "boards", "article.article"),
    direct("/explore", "explore", ".boardtiles .offer"),
    retry_profile, expired_session, broken_code, ordinary_user,
)
