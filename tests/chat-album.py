"""Chat album and text deletion through the built web entry point."""
import re
import time
from playwright.sync_api import expect
from isolated_web import BASE, DEMO, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
SAMPLE = DEMO[MESSAGES]["json"]
IMAGE = next((ROOT / "demo/media").glob("*.jpg"))
PHOTO = MESSAGES + "/21/photo"


def menu(page, label):
    return page.get_by_role("menuitem", name=label, exact=True)


def open_actions(page, index=-1):
    trigger = button(page, "메시지 메뉴").nth(index)
    if page.viewport_size["width"] < 700:
        trigger.tap()
    else:
        page.locator(".bubble").nth(index).hover()
        trigger.click()


def start(page, handlers, rows):
    page.set_default_timeout(10000)
    page.add_init_script("""window.copied = []; window.revoked = [];
        Object.defineProperty(navigator, "clipboard", {value: {
          writeText: async text => window.copied.push(text)
        }});
        const revoke = URL.revokeObjectURL.bind(URL);
        URL.revokeObjectURL = url => { window.revoked.push(url); revoke(url); };
    """)
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "albumSupported": True})
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    for index in range(1, 6):
        path = PHOTO if index == 1 else PHOTO + "/" + str(index)
        handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    picker = page.locator(".composer input[type=file]")
    expect(picker).to_have_attribute("multiple", "")
    return field(page, "메시지"), picker


def album(key, count, caption=""):
    deadline = int(time.time() * 1000) + 1200000
    return {**SAMPLE[2], "id": 21, "requestId": key, "kind": "PHOTO", "revision": 0,
            "content": caption, "photo": {"url": PHOTO},
            "additionalPhotos": [{"url": PHOTO + "/" + str(i)} for i in range(2, count + 1)],
            "photoDeleteUntil": deadline, "textDeleteUntil": deadline if caption else None}


def upload_key(route, count):
    data = route.request.post_data_buffer
    assert data.count(b'name="images"') == count
    return re.search(rb'name="requestId"\r\n\r\n([a-f0-9-]{36})', data)[1].decode()


def retry_and_reload(page, handlers):
    rows, keys = [SAMPLE[1]], []
    caption = "같이 보낸 사진"

    def send(route):
        keys.append(upload_key(route, 2))
        assert caption.encode() in route.request.post_data_buffer
        if len(keys) == 1:
            rows.append(album(keys[0], 2, caption))
            return route.abort()  # The server committed, but the acknowledgement was lost.
        route.fulfill(json=rows[-1])

    handlers["POST", ROOM + "/albums"] = send
    text, picker = start(page, handlers, rows)
    thumbs = page.locator(".attachment img")
    picker.set_input_files([IMAGE, IMAGE])
    expect(thumbs).to_have_count(2)
    picker.set_input_files(IMAGE)
    expect(thumbs).to_have_count(3)
    urls = thumbs.evaluate_all("nodes => nodes.map(n => n.src)")
    button(page, "2번 사진 선택 취소").click()
    expect(thumbs).to_have_count(2)
    page.wait_for_function("url => revoked.includes(url)", arg=urls[1])
    text.fill(caption)
    expect(page.locator(".composer")).not_to_contain_text(IMAGE.name)
    expect(page.locator(".composer")).not_to_contain_text("사진 먼저")
    text.dispatch_event("compositionstart")
    text.press("Enter")
    text.dispatch_event("compositionend")
    assert not keys
    text.press("Enter")
    expect(page.locator(".composer [role=alert]")).to_be_visible()
    expect(text).to_have_value(caption)
    expect(thumbs).to_have_count(2)
    text.press("Enter")
    expect(text).to_have_value("")
    page.wait_for_function("urls => urls.every(x => revoked.includes(x))", arg=urls)
    assert len(keys) == 2 and keys[0] == keys[1]
    expect(page.locator(".bubble")).to_have_count(2)
    page.reload()
    bubble = page.locator(".bubble").last
    expect(bubble).to_contain_text(caption)
    expect(bubble.get_by_role("link", name="사진 저장")).to_have_count(2)
    open_actions(page)
    menu(page, "복사").click()
    assert page.evaluate("copied") == [caption]
    open_actions(page)
    menu(page, "답장하기").click()
    expect(page.locator(".reply-preview")).to_contain_text(caption)
    text.press("Escape")
    button(page, "채팅 사진 2/2 크게 보기").click()
    expect(page.get_by_role("dialog")).to_be_visible()


def limits_and_photo_only(page, handlers):
    rows = [SAMPLE[1]]

    def send(route):
        key = upload_key(route, 5)
        assert b'name="content"' not in route.request.post_data_buffer
        rows.append(album(key, 5))
        route.fulfill(json=rows[-1])

    handlers["POST", ROOM + "/albums"] = send
    text, picker = start(page, handlers, rows)
    thumbs = page.locator(".attachment img")
    alert = page.locator(".composer [role=alert]")
    picker.set_input_files(IMAGE)
    expect(thumbs).to_have_count(1)
    picker.set_input_files([IMAGE] * 5)
    expect(alert).to_contain_text("5장")
    picker.set_input_files({"name": "large.jpg", "mimeType": "image/jpeg", "buffer": bytes(5 * 1024 * 1024)})
    expect(alert).to_contain_text("5 MiB")
    picker.set_input_files({"name": "invalid.jpg", "mimeType": "image/jpeg", "buffer": b"invalid"})
    expect(alert).to_contain_text("열 수 없어요")
    expect(thumbs).to_have_count(1)
    picker.set_input_files([IMAGE] * 4)
    expect(thumbs).to_have_count(5)
    expect(text).to_be_in_viewport(ratio=1)
    button(page, "메시지 보내기").click()
    expect(thumbs).to_have_count(0)
    expect(page.locator(".chat-album img")).to_have_count(5)
    open_actions(page)
    expect(menu(page, "삭제하기")).to_be_visible()
    expect(page.get_by_role("menuitem")).to_have_count(2)
    expect(menu(page, "복사")).to_have_count(0)


def ownership_and_deletion(page, handlers):
    now = int(time.time() * 1000)
    rows = [{**SAMPLE[0], "textDeleteUntil": now - 1}, {**SAMPLE[1], "textDeleteUntil": now + 295000},
            {**SAMPLE[2], "textDeleteUntil": now + 295000}]
    requests = []

    def remove(route):
        requests.append(route.request.method)
        if len(requests) == 1:
            return route.fulfill(status=403, json={"message": "삭제할 수 없습니다."})
        rows[-1] = {**rows[-1], "content": "삭제된 메시지", "contentDeletedAt": "2026-12-17T11:02:03",
                    "textDeleteUntil": None, "revision": 1}
        route.fulfill(json=rows[-1])

    handlers["DELETE", MESSAGES + "/12/text"] = remove
    start(page, handlers, rows)
    triggers = button(page, "메시지 메뉴")
    for i in (0, 1):
        open_actions(page, i)
        expect(menu(page, "답장하기")).to_be_visible()
        expect(menu(page, "삭제하기")).to_have_count(0)
        page.keyboard.press("Escape")
    page.on("dialog", lambda d: d.accept())
    triggers.last.press("Shift+F10")
    menu(page, "삭제하기").press("Enter")
    expect(page.locator(".msg [role=alert]")).to_be_visible()
    expect(page.locator(".bubble").last).to_have_text(SAMPLE[2]["content"])
    page.locator(".bubble").last.click(button="right")
    menu(page, "삭제하기").click()
    expect(page.locator(".bubble").last).to_have_text("삭제된 메시지")
    page.reload()
    expect(page.locator(".bubble").last).to_have_text("삭제된 메시지")
    page.locator(".bubble").last.click(button="right")
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(menu(page, "복사")).to_have_count(0)
    assert requests == ["DELETE", "DELETE"]


def leave_during_album(page, handlers):
    pending = []
    listing = DEMO["/api/chat/rooms/my/page?page=0&size=20"]["json"]
    other = {**DEMO[ROOM]["json"], "id": 6, "name": "다른 대화방"}
    handlers["GET", "/api/chat/rooms/my/page"] = lambda r: r.fulfill(json={
        **listing, "content": [DEMO[ROOM]["json"], other], "totalElements": 2,
    })
    handlers["GET", "/api/chat/rooms/6"] = lambda r: r.fulfill(json=other)
    handlers["GET", "/api/chat/rooms/6/messages"] = lambda r: r.fulfill(json=[])
    handlers["POST", ROOM + "/albums"] = pending.append
    text, picker = start(page, handlers, [SAMPLE[1]])
    text.fill("방을 이동해도 여기에만 보냅니다")
    picker.set_input_files(IMAGE)
    expect(page.locator(".attachment img")).to_be_visible()
    with page.expect_request(BASE + ROOM + "/albums"):
        text.press("Enter")
    with page.expect_event("requestfailed", predicate=lambda r: r.url == BASE + ROOM + "/albums"):
        if page.viewport_size["width"] < 700:
            page.locator("main a.back").click()
        else:
            page.locator('.roomrow[href="/chats/6"]').click()
    if page.viewport_size["width"] < 700:
        page.locator('.roomrow[href="/chats/6"]').click()
    expect(page).to_have_url(BASE + "/chats/6")
    expect(page.get_by_text("첫 메시지를 보내보세요.")).to_be_visible()
    assert upload_key(pending[0], 1)
    pending[0].abort()
    expect(text).to_have_value("")
    expect(page.locator(".attachment")).to_have_count(0)

def mixed_removal(page, handlers, first, count):
    rows = [album("78ce6231-a974-4ee7-9a3d-e9efc93f9609", count, "남겨둘 내용")]
    calls, questions = [], []
    deleted = "2026-12-17T11:02:03"

    def remove(route):
        part = route.request.url.rsplit("/", 1)[-1]
        calls.append(part)
        if len(calls) == 1:
            return route.fulfill(status=503, json={"message": "다시 시도해주세요."})
        row = rows[0]
        row["revision"] += 1
        if part == "text":
            row.update(content="삭제된 메시지", contentDeletedAt=deleted, textDeleteUntil=None)
        else:
            row.update(photo={"deletedAt": deleted}, additionalPhotos=[], photoDeleteUntil=None)
        route.fulfill(json=row)

    handlers["DELETE", PHOTO] = handlers["DELETE", MESSAGES + "/21/text"] = remove
    text, _ = start(page, handlers, rows)
    bubble = page.locator(".bubble")
    trigger = button(page, "메시지 메뉴")
    expect(bubble.locator("img[src]")).to_have_count(count)
    bubble.click(button="right")
    expect(page.get_by_role("menuitem")).to_have_text(["답장하기", "복사", "삭제하기"])
    menu(page, "삭제하기").press("Enter")
    expect(menu(page, "글만 삭제")).to_be_focused()
    photo_label = "사진만 삭제" if count == 1 else "묶음 사진만 삭제"
    expect(menu(page, photo_label)).to_be_visible()
    page.keyboard.press("Escape")
    expect(menu(page, "답장하기")).to_be_focused()
    menu(page, "답장하기").press("Enter")
    text.fill("작성하던 답안")
    page.on("dialog", lambda d: (questions.append(d.message), d.accept()))
    for attempt in range(2):
        open_actions(page)
        menu(page, "삭제하기").click()
        menu(page, "글만 삭제" if first == "text" else photo_label).click()
        if not attempt:
            expect(page.locator(".msg [role=alert]")).to_be_visible()
            expect(page.locator(".reply-preview")).to_be_visible()
            expect(bubble.locator("img")).to_have_count(count)
            expect(bubble).to_contain_text("남겨둘 내용")
    expect(page.locator(".reply-preview")).to_have_count(0)
    expect(text).to_have_value("작성하던 답안")
    assert calls == [first, first]
    assert all(("사진은 남습니다" if first == "text" else "글은 남습니다") in q for q in questions)
    bubble.hover()
    expect(button(page, "답장하기")).to_have_count(0)
    bubble.click(button="right")
    expect(menu(page, "답장하기")).to_have_count(0)
    expect(menu(page, "삭제하기")).to_be_visible()
    if first == "text":
        expect(bubble).to_contain_text("삭제된 글")
        expect(bubble).not_to_contain_text("남겨둘 내용")
        expect(menu(page, "복사")).to_have_count(0)
        page.keyboard.press("Escape")
        expect(bubble.get_by_role("link", name="사진 저장")).to_have_count(count)
        bubble.locator("img").last.click()
        expect(page.get_by_role("dialog")).to_be_visible()
        page.keyboard.press("Escape")
    else:
        expect(bubble).to_contain_text("삭제된 사진")
        expect(bubble.locator("img")).to_have_count(0)
        menu(page, "복사").click()
        assert page.evaluate("copied") == ["남겨둘 내용"]
    trigger.press("Shift+F10")
    expect(menu(page, "답장하기")).to_have_count(0)
    menu(page, "삭제하기").press("Enter")
    expect(bubble).to_have_text("삭제된 메시지")
    assert calls == [first, first, "photo" if first == "text" else "text"]
    page.reload()
    expect(bubble).to_have_text("삭제된 메시지")
    bubble.hover()
    expect(button(page, "답장하기")).to_have_count(0)
    expect(trigger).to_have_count(0)
    bubble.click(button="right")
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(bubble.locator("img")).to_have_count(0)


def caption_first(page, handlers):
    mixed_removal(page, handlers, "text", 2)


def photo_first(page, handlers):
    mixed_removal(page, handlers, "photo", 1)


run(retry_and_reload, limits_and_photo_only, ownership_and_deletion, leave_during_album,
    caption_first, photo_first)
