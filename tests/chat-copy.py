"""Copy text only on request, with a local Clipboard API double and synthetic chats."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
ROWS = DEMO[MESSAGES]["json"]
TEXT = "  첫 줄 👋\n둘째 줄  "
SHARED = "도움 요청\nhaazyrn:///features/errand-detail?id=6"


def enter(page, handlers, rows, mode="allow"):
    page.add_init_script("""window.writes = [];
        window.mode = '%s';
        Object.defineProperty(navigator, 'clipboard', {
          value: window.mode === 'missing' ? undefined : {
            writeText(value) {
              writes.push(value);
              if (window.mode === 'deny') return Promise.reject(new Error('denied'));
              if (window.mode === 'wait') {
                return new Promise((resolve, reject) => { window.pending = { resolve, reject }; });
              }
              return Promise.resolve();
            },
          },
        });""" % mode)
    handlers["GET", MESSAGES] = lambda route: route.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda route: route.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    assert page.evaluate("writes") == []
    return page.get_by_role("menuitem", name="복사", exact=True)


def open_menu(page, index=0):
    trigger = button(page, "메시지 메뉴").nth(index)
    trigger.press("Enter")
    expect(page.get_by_role("menuitem", name="답장하기")).to_be_focused()
    return trigger


def original_text(page, handlers):
    rows = [{**ROWS[0], "content": TEXT}, ROWS[1], {**ROWS[2], "content": SHARED}]
    copy = enter(page, handlers, rows)
    expect(copy).to_have_count(0)
    draft = field(page, "메시지")
    draft.fill("작성 중인 내용")
    open_menu(page)
    expect(copy).to_have_attribute("aria-describedby", f"message-{rows[0]['id']}")
    copy.first.press("Enter")
    expect(page.locator(".toast")).to_contain_text("메시지를 복사했어요")
    open_menu(page, 1)
    copy.press("Space")
    open_menu(page, 2)
    if page.viewport_size["width"] < 700:
        copy.tap()
    else:
        copy.click()
    assert page.evaluate("writes") == [TEXT, rows[1]["content"], "도움 요청"]
    expect(draft).to_have_value("작성 중인 내용")
    expect(page.locator('.bubble a[href="/errands/6"]')).to_have_text("도움 요청")
    expect(page.locator(".msgmeta a")).to_have_count(1)


def photos(page, handlers):
    path = MESSAGES + "/11/photo"
    rows = [
        {**ROWS[1], "kind": "PHOTO", "photo": {"url": path}},
        {**ROWS[2], "kind": "PHOTO", "photo": {"deletedAt": "2026-12-12T01:00:00Z"}},
    ]
    handlers["GET", path] = lambda route: route.fulfill(
        path=next((ROOT / "demo/media").glob("*.jpg")), content_type="image/jpeg",
    )
    copy = enter(page, handlers, rows)
    expect(page.locator(".bubble img")).to_be_visible()
    expect(page.locator(".bubble").last).to_have_text("삭제된 사진")
    open_menu(page, 0)
    expect(copy).to_have_count(0)
    page.keyboard.press("Escape")
    page.locator(".bubble").last.click(button="right")
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(button(page, "메시지 메뉴")).to_have_count(1)
    assert page.evaluate("writes") == []


def denied(page, handlers):
    copy = enter(page, handlers, [{**ROWS[1], "content": TEXT}], "deny")
    trigger = open_menu(page)
    copy.press("Enter")
    original = page.get_by_role("textbox", name="메시지 원문")
    expect(original).to_be_focused()
    expect(original).to_have_value(TEXT)
    assert original.evaluate("el => el.readOnly && el.selectionStart === 0 && el.selectionEnd === el.value.length")
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    page.evaluate("window.mode = 'allow'")
    open_menu(page)
    copy.press("Enter")
    expect(page.locator(".toast")).to_contain_text("메시지를 복사했어요")
    assert page.evaluate("writes") == [TEXT, TEXT]


def missing_api(page, handlers):
    copy = enter(page, handlers, [{**ROWS[1], "content": SHARED}], "missing")
    trigger = open_menu(page)
    copy.click()
    dialog = page.get_by_role("dialog", name="메시지 직접 복사")
    expect(dialog).to_be_visible()
    expect(dialog.locator("textarea")).to_have_value("도움 요청")
    dialog.get_by_role("button", name="닫기").click()
    expect(dialog).to_have_count(0)
    expect(trigger).to_be_focused()
    assert page.evaluate("writes") == []


def replaced(page, handlers):
    rows = [ROWS[1]]
    copy = enter(page, handlers, rows, "wait")
    open_menu(page)
    copy.press("Enter")
    expect(page.get_by_role("menuitem", name="복사 중")).to_have_attribute("aria-disabled", "true")
    page.get_by_role("menuitem", name="복사 중").press("Enter")
    assert page.evaluate("writes") == [ROWS[1]["content"]]
    rows[0] = {**rows[0], "content": "변경된 메시지"}
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text("변경된 메시지")
    page.evaluate("window.pending.resolve()")
    expect(copy).to_have_count(0)
    expect(page.locator(".toast")).to_have_count(0)
    page.evaluate("window.mode = 'allow'")
    open_menu(page)
    copy.press("Enter")
    expect(page.locator(".toast")).to_be_visible()
    assert page.evaluate("writes") == [ROWS[1]["content"], "변경된 메시지"]


def leave_during_copy(page, handlers):
    handlers["GET", ROOM + "/invitations"] = lambda route: route.fulfill(json=[])
    copy = enter(page, handlers, [ROWS[1]], "wait")
    open_menu(page)
    copy.press("Enter")
    expect(page.get_by_role("menuitem", name="복사 중")).to_have_attribute("aria-disabled", "true")
    page.locator('main a[href="/chats/5/members"]').click()
    expect(page).to_have_url(BASE + "/chats/5/members")
    expect(copy).to_have_count(0)
    page.evaluate("window.pending.reject(new Error('late failure'))")
    expect(page.get_by_role("dialog", name="메시지 직접 복사")).to_have_count(0)
    assert page.evaluate("writes") == [ROWS[1]["content"]]


run(original_text, photos, denied, missing_api, replaced, leave_during_copy)
