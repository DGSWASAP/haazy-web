"""Switch a signed-in tab to a newer Vercel build using only local fixtures."""
import json

from playwright.sync_api import expect

from isolated_web import BASE, HEADERS, ROOT, STATIC, button, field, login, run

VERSION = json.loads((STATIC / "version.json").read_text())["version"]
ROOM = "/api/chat/rooms/5"


def update_from_chat(page, handlers):
    page.clock.install()
    page.context.add_cookies([{"url": BASE, "name": "sample", "value": "local"}])
    # The tab started before the deployment. Its next document is the current build.
    old = (STATIC / "index.html").read_text().replace(VERSION, "0" * 64)
    page.route(BASE + "/chats/5", lambda r: r.fulfill(
        body=old, headers=HEADERS, content_type="text/html"), times=1)
    handlers["GET", ROOM + "/messages"] = lambda r: r.fulfill(json=[{
        "id": 18, "chatRoomId": 5, "senderId": 525, "senderNickname": "구름",
        "senderAvatarId": "star", "senderAvailable": True,
        "content": "함께 볼 글\nhaazyrn:///features/errand-detail?id=6",
        "createdAt": "2026-12-15T15:00:00",
    }])
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    draft = field(page, "메시지")
    draft.fill("보내기 전")
    file = next((ROOT / "demo/media").glob("*.jpg"))
    picker = page.locator(".composer input[type=file]")
    picker.set_input_files(file)
    update = button(page, "새 버전 적용")
    expect(update).to_have_count(0)
    with page.expect_request(BASE + "/version.json") as check:
        page.clock.fast_forward(61_000)
    assert not {"authorization", "cookie", "referer"}.intersection(check.value.all_headers())
    expect(update).to_be_in_viewport(ratio=1)
    expect(page.locator(".accountlink .avatar")).to_be_in_viewport(ratio=1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.once("dialog", lambda d: d.dismiss())
    update.click()
    expect(draft).to_have_value("보내기 전")
    expect(picker).to_have_accessible_description(file.name + " 첨부 대기")

    button(page, file.name + " 선택 취소").click()
    draft.fill("")
    page.once("dialog", lambda d: d.accept())
    with page.expect_request(BASE + "/chats/5"):
        update.click()
    expect(page.locator('meta[name="haazy-version"]')).to_have_attribute("content", VERSION)
    expect(page.locator(".msg .sender-button .avatar")).to_have_text("★")
    expect(update).to_have_count(0)

    # Follow an incoming shared errand, the same path as opening it in the chat.
    page.get_by_role("link", name="함께 볼 글").click()
    expect(page).to_have_url(BASE + "/errands/6")
    page.locator(".gallery img").first.click()
    viewer = page.get_by_role("dialog")
    image = viewer.locator("img")
    image.evaluate("img => img.decode()")
    assert image.evaluate("""el => {
        const r = el.getBoundingClientRect();
        return Math.abs(r.left + r.right - innerWidth) < 2 &&
            Math.abs(r.top + r.bottom - innerHeight) < 2;
    }""")
    assert len(page.context.pages) == 1
    button(viewer, "사진 닫기").click()
    expect(viewer).to_have_count(0)
    expect(page).to_have_url(BASE + "/errands/6")


def retry_on_return(page, handlers):
    page.clock.install()
    replies = [
        {"status": 503, "json": {}}, {"body": "unavailable"}, {"json": {"version": "unknown"}},
        {"json": {"version": VERSION}}, {"json": {"version": "1" * 64}},
    ]
    handlers["GET", "/version.json"] = lambda r: r.fulfill(**replies.pop(0))
    login(page, "/chats/5")
    field(page, "메시지").fill("남겨둘 내용")
    update = button(page, "새 버전 적용")
    page.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true})")
    page.clock.fast_forward(61_000)
    page.evaluate("delete document.hidden")
    assert len(replies) == 5
    with page.expect_response(BASE + "/version.json"):
        page.evaluate("""() => {
            document.dispatchEvent(new Event('visibilitychange'));
            window.dispatchEvent(new Event('focus'));
        }""")
    for remaining in (4, 3, 2, 1):
        expect(update).to_have_count(0)
        assert len(replies) == remaining
        with page.expect_response(BASE + "/version.json"):
            page.clock.fast_forward(61_000)
    expect(update).to_be_visible()
    expect(field(page, "메시지")).to_have_value("남겨둘 내용")


run(update_from_chat, retry_on_return)
