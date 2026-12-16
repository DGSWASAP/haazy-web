"""Real links during dynamic imports, shared modules, and abandoned requests."""
import re

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, login, run

ACCOUNT = re.compile(r"/assets/account-[^/]+\.js$")
CHAT = re.compile(r"/assets/chat-[^/]+\.js$")
ROOMS = "/api/chat/rooms/my/page?page=0&size=20"


def follow(page, path):
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    page.locator(f'.sidebar a[href="{path}"]').first.press("Enter")
    expect(page).to_have_url(BASE + path)


def delay_entry(page, path, chunk):
    login(page, "/login")
    expect(page.locator(".showcase .offer").first).to_be_visible()
    pending = []
    page.route(chunk, lambda route: pending.append(route))
    with page.expect_request(chunk):
        follow(page, path)
    expect(page.locator("main [role=status]")).to_have_text("불러오는 중…")
    return pending


def change_destination(page, handlers):
    pending = delay_entry(page, "/me", ACCOUNT)
    follow(page, "/settings")
    expect(page.locator("main [role=status]")).to_be_visible()
    pending[0].fallback()
    expect(page.locator(".settingslayout .profilecard")).to_be_visible()
    expect(page.locator(".profilelayout")).to_have_count(0)
    page.go_back()
    expect(page.locator(".profilelayout .profilecard")).to_be_visible()
    assert len(pending) == 1


def abandoned_failure(page, handlers):
    pending = delay_entry(page, "/settings", ACCOUNT)
    page.go_back()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    with page.expect_response(ACCOUNT):
        pending[0].fulfill(status=404, body="Old code unavailable")
    page.unroute(ACCOUNT)
    expect(page.locator("main [role=alert]")).to_have_count(0)
    follow(page, "/me")
    expect(page.locator("main [role=alert]")).to_contain_text("화면을 불러오지 못했습니다.")
    button(page, "페이지 새로고침").click()
    expect(page.locator(".profilelayout .profilecard")).to_be_visible()


def return_before_chat_load(page, handlers):
    reads = []

    def rooms(route):
        reads.append(route.request.url)
        data = DEMO[ROOMS]["json"]
        first = {**data["content"][0], "name": f"조회 {len(reads)}"}
        route.fulfill(json={**data, "content": [first]})

    handlers["GET", "/api/chat/rooms/my/page"] = rooms
    with page.expect_response(BASE + ROOMS):
        pending = delay_entry(page, "/chats", CHAT)
    page.go_back()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    follow(page, "/chats")
    with page.expect_response(BASE + ROOMS):
        pending[0].fallback()
    expect(page.locator(".roomrow").first).to_contain_text("조회 2")
    assert len(reads) == 2 and len(pending) == 1


def shared_chat_directory(page, handlers):
    scripts, lists = [], []

    def record(request):
        if re.search(r"/assets/(chatApi|chatNames|chatDirectory)-[^/]+\.js$", request.url):
            scripts.append(request.url)
        if request.url.startswith(BASE + "/api/chat/rooms/my"):
            lists.append(request.url)

    page.on("request", record)
    login(page, "/community")
    article = page.locator('.communitylist a[href="/community/6"]').first
    expect(article).to_be_visible()
    assert not scripts and not lists
    article.click()
    expect(button(page, "공유")).to_be_visible()
    assert len(scripts) == 1 and not lists
    follow(page, "/me")
    expect(page.locator(".profilelayout .profilecard")).to_be_visible()
    assert len(scripts) == 1 and not lists
    follow(page, "/chats")
    expect(page.locator(".roomrow").first).to_be_visible()
    assert len(scripts) == 1 and lists == [BASE + ROOMS]


run(change_destination, abandoned_failure, return_before_chat_load, shared_chat_directory)
