"""Consult a room's membership from the list without opening or marking its messages."""
from urllib.parse import parse_qs, urlsplit

from isolated_web import BASE, DEMO, button, expect, field, login, run

ROOMS = "/api/chat/rooms/my/page"
LIST = DEMO[ROOMS + "?page=0&size=20"]["json"]
ROOM = "/api/chat/rooms/5"
DETAIL = DEMO[ROOM]["json"]
TOGGLE = "대화방 정보 버튼 표시"


def start(page, handlers, title="자료 모임", duplicate=False):
    def listing(route):
        number = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        item = {**LIST["content"][0], "id": 5, "name": title, "unreadCount": 1}
        last = [item, {**item, "id": 9007199254740993}] if duplicate else [item]
        rows = last if number else [{**item, "id": i + 10} for i in range(20)]
        route.fulfill(json={**LIST, "content": rows, "page": number, "hasNext": not number,
                            "totalPages": 2, "totalElements": 20 + len(last)})

    handlers["GET", ROOMS] = listing
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DETAIL, "name": title, "canInvite": False})
    messages = []
    page.on("request", lambda r: messages.append(r.method) if "/messages" in r.url or r.url.endswith("/read") else None)
    login(page, "/chats")
    button(page, "다음").press("Enter")
    expect(page.locator(".roomlist .pager span")).to_have_text("2페이지")
    expect(page.locator(".roomrow")).to_have_count(2 if duplicate else 1)
    toggle = button(page, TOGGLE)
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(page.locator('.roomlist a[href$="/members"]')).to_have_count(0)
    toggle.press("Enter")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    return messages


def keep_list(page, handlers):
    messages = start(page, handlers)
    search = field(page, "검색")
    search.fill("자료")
    shortcut = page.get_by_role("link", name="자료 모임 대화방 정보", exact=True)
    expect(shortcut).to_be_visible()
    for native in (False, True):
        shortcut.press("Enter")
        expect(page).to_have_url(BASE + "/chats/5/members")
        expect(page.get_by_role("heading", name="자료 모임")).to_be_visible()
        expect(button(page, "회원 검색")).to_have_count(0)
        if native:
            page.go_back()
        else:
            back = page.locator("main a.back")
            expect(back).to_have_attribute("href", "/chats")
            back.press("Enter")
        expect(page).to_have_url(BASE + "/chats")
        expect(search).to_have_value("자료")
        expect(page.locator(".roomlist .pager span")).to_have_text("2페이지")
        expect(page.locator(".roomrow .unreaddot")).to_have_count(1)
        expect(shortcut).to_be_visible()
        assert "자료" not in page.evaluate("JSON.stringify(history.state)")
    button(page, TOGGLE).press("Enter")
    expect(shortcut).to_have_count(0)
    assert messages == []


def duplicate_and_denied(page, handlers):
    messages = start(page, handlers, duplicate=True)
    first = page.locator('.roomlist a[href="/chats/5/members"]')
    other = page.locator('.roomlist a[href="/chats/9007199254740993/members"]')
    assert "방 번호 5" in first.get_attribute("aria-label")
    assert "방 번호 9007199254740993" in other.get_attribute("aria-label")
    handlers["GET", "/api/chat/rooms/9007199254740993"] = lambda r: r.fulfill(status=403, json={})
    other.click()
    expect(page.locator("main [role=alert]")).to_be_visible()
    expect(button(page, "채팅방 나가기")).to_have_count(0)
    page.locator("main a.back").press("Enter")
    expect(first).to_be_visible()
    assert not messages


def long_room(page, handlers):
    messages = start(page, handlers, "합성" * 50)
    row = page.locator(".roomrow").bounding_box()
    link = page.locator('.roomlist a[href$="/members"]').bounding_box()
    assert row["x"] + row["width"] <= link["x"] + 1
    assert link["width"] >= 36 and link["x"] + link["width"] <= page.viewport_size["width"]
    assert not messages


def ordinary_entry(page, handlers):
    handlers["GET", ROOM + "/invitations"] = lambda r: r.fulfill(json=[])
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(3)
    expect(button(page, TOGGLE)).to_have_count(0)
    page.get_by_role("link", name="대화방 정보", exact=True).press("Enter")
    expect(page.locator("main a.back")).to_have_attribute("href", "/chats/5")


run(keep_list, duplicate_and_denied, long_room, ordinary_entry)
