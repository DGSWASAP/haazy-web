"""Browser regression for the actual composer and message actions with synthetic traffic."""
import time
import re
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect
from isolated_web import BASE, DEMO, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
SAMPLE = DEMO[MESSAGES]["json"]
IMAGE = next((ROOT / "demo/media").glob("*.jpg"))
SHARED = "모임 안내\nhaazyrn:///features/home/Home?postId=6"
LINK = "주소 https://example.org/a?x=1&y=2 다음 https://example.org/b"


def item(page, text):
    return page.get_by_role("menuitem", name=text, exact=True)


def enter(page, handlers, rows):
    page.set_default_timeout(7500)
    page.add_init_script("""window.writes = [];
      Object.defineProperty(navigator, 'clipboard', {value: {
        writeText: async text => {window.writes.push(text)}
      }})""")
    def lookup(route):
        ids = parse_qs(urlsplit(route.request.url).query)["ids"]
        route.fulfill(json=[row for row in rows if str(row["id"]) in ids])

    handlers["GET", MESSAGES + "/lookup"] = lookup
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    expect(button(page, "메시지 메뉴")).to_have_count(sum(not (row.get("photo") or {}).get("deletedAt") for row in rows))
    expect(page.get_by_role("menu")).to_have_count(0)
    return field(page, "메시지")


def menu_navigation(page, handlers):
    text = enter(page, handlers, [{**SAMPLE[1], "content": LINK}])
    bubble = page.locator(".bubble")
    trigger = button(page, "메시지 메뉴")
    menu = page.get_by_role("menu")
    assert text.evaluate("el => el.dispatchEvent(new MouseEvent('contextmenu', {bubbles:true,cancelable:true}))")
    bubble.click(button="right")
    expect(item(page, "답장하기")).to_be_focused()
    expect(item(page, "삭제하기")).to_have_count(0)
    page.keyboard.press("ArrowDown")
    expect(item(page, "복사")).to_be_focused()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    trigger.press("Shift+F10")
    expect(menu).to_be_in_viewport(ratio=1)
    page.keyboard.press("End")
    expect(item(page, "메시지 신고")).to_be_focused()
    page.keyboard.press("ArrowUp")
    expect(item(page, "복사")).to_be_focused()
    page.keyboard.press("Enter")
    expect(menu).to_have_count(0)
    assert page.evaluate("writes") == [LINK]
    if page.viewport_size["width"] < 700:
        trigger.tap()
    else:
        bubble.hover()
        quick = button(page, "답장하기")
        expect(quick).to_have_text("")
        expect(page.locator(".message-tools")).to_have_css("opacity", "1")
        quick.click()
        expect(text).to_be_focused()
        text.press("Escape")
        expect(page.locator(".reply-preview")).to_have_count(0)
        trigger.click()
    expect(menu).to_be_visible()
    text.click()
    expect(menu).to_have_count(0)
    expect(text).to_be_focused()
    bubble.evaluate("""el => el.dispatchEvent(new MouseEvent('contextmenu', {
        bubbles:true,cancelable:true,clientX:innerWidth-1,clientY:innerHeight-1}))""")
    expect(menu).to_be_in_viewport(ratio=1)
    page.set_viewport_size({"width": 320, "height": 303})
    expect(menu).to_be_in_viewport(ratio=1)
    page.keyboard.press("Escape")


def shared_reply(page, handlers):
    rows = [{**SAMPLE[1], "content": SHARED}]
    sent = []

    def deliver(route):
        data = route.request.post_data_json
        sent.append(data)
        rows.append({**SAMPLE[2], **data})
        route.fulfill(json=rows[-1])

    handlers["POST", MESSAGES] = deliver
    text = enter(page, handlers, rows)
    shared = page.locator('.bubble a[href="/community/6"]')
    shared.click(button="right")
    item(page, "답장하기").click()
    expect(text).to_be_focused()
    preview = page.locator(".reply-preview")
    expect(preview).to_contain_text("모임 안내")
    expect(preview).not_to_contain_text("haazyrn")
    text.fill("가" * 1000)
    expect(button(page, "메시지 보내기")).to_be_disabled()
    expect(page.locator(".composer [role=alert]")).to_contain_text("1,000자")
    button(page, "답장 취소").click()
    expect(text).to_have_value("가" * 1000)
    expect(button(page, "메시지 보내기")).to_be_enabled()
    text.fill("갈게요")
    shared.click(button="right")
    item(page, "답장하기").press("Enter")
    text.press("Enter")
    expect(preview).to_have_count(0)
    expect(page.locator(".bubble blockquote")).to_have_text("모임 안내이전 답장 · 원문 연결 없음")
    expect(page.locator(".linked-quote")).to_have_count(0)
    assert len(sent) == 1 and sent[0]["content"] == "↪ 「모임 안내」\n갈게요"
    assert set(sent[0]) == {"requestId", "content"}
    page.reload()
    expect(page.locator(".bubble blockquote")).to_have_text("모임 안내이전 답장 · 원문 연결 없음")
    expect(page.locator(".linked-quote")).to_have_count(0)
    page.locator(".bubble").last.click(button="right")
    item(page, "복사").click()
    assert page.evaluate("writes") == ["갈게요"]
    shared.click()
    expect(page).to_have_url(BASE + "/community/6")


def photo_reply(page, handlers):
    path = MESSAGES + "/11/photo"
    rows = [
        {**SAMPLE[1], "kind": "PHOTO", "photo": {"url": path}},
        {**SAMPLE[2], "kind": "PHOTO", "photo": {"deletedAt": "2026-12-12T01:00:00Z"}},
    ]
    handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    text = enter(page, handlers, rows)
    page.locator(".bubble").first.click(button="right")
    expect(page.get_by_role("menuitem")).to_have_text(["답장하기", "메시지 신고"])
    item(page, "답장하기").click()
    expect(page.locator(".reply-preview span")).to_have_text("사진")
    expect(text).to_be_focused()
    text.press("Escape")
    page.locator(".bubble").last.click(button="right")
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(page.locator(".msg").last.get_by_role("button")).to_have_count(0)
    button(page, "채팅 사진 크게 보기").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("link", name="사진 저장")).to_be_visible()


def photo_key(route):
    return re.search(rb'name="requestId"\r\n\r\n([a-f0-9-]{36})', route.request.post_data_buffer)[1].decode()


def attachment_retry(page, handlers):
    rows, posts, photos = [SAMPLE[1]], [], []
    path = MESSAGES + "/21/photo"

    def upload(route):
        key = photo_key(route)
        photos.append(key)
        if len(photos) == 1:
            return route.abort()
        rows.append({**SAMPLE[2], "id": 21, "requestId": key, "kind": "PHOTO",
                     "content": None, "photo": {"url": path}})
        route.fulfill(json=rows[-1])

    def deliver(route):
        data = route.request.post_data_json
        posts.append(data)
        if len(posts) == 1:
            rows.append({**SAMPLE[2], **data, "id": 22})
            return route.abort()
        route.fulfill(json=rows[-1])

    handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    handlers["POST", ROOM + "/photos"] = upload
    handlers["POST", MESSAGES] = deliver
    text = enter(page, handlers, rows)
    picker = page.locator('.composer input[type="file"]')
    picker.set_input_files({"name": "긴사진이름" * 20 + ".jpg", "mimeType": "image/jpeg", "buffer": IMAGE.read_bytes()})
    expect(page.locator(".attachment")).to_be_visible()
    expect(text).to_be_editable()
    text.fill("같이 보내요")
    text.dispatch_event("compositionstart")
    text.press("Enter")
    text.dispatch_event("compositionend")
    assert not photos and not posts
    expect(text).to_be_in_viewport(ratio=1)
    text.press("Enter")
    alert = page.locator(".composer [role=alert]")
    expect(alert).to_be_visible()
    assert len(photos) == 1 and not posts
    expect(text).to_have_value("같이 보내요")
    expect(page.locator(".attachment")).to_be_visible()
    text.press("Enter")
    expect(alert).to_contain_text("사진은 보냈어요")
    expect(page.locator(".attachment")).to_have_count(0)
    expect(text).to_have_value("같이 보내요")
    text.press("Enter")
    expect(text).to_have_value("")
    expect(page.locator(".bubble")).to_have_count(3)
    assert len(photos) == 2 and photos[0] == photos[1]
    assert len(posts) == 2 and posts[0] == posts[1] and posts[0]["requestId"] != photos[0]
    assert posts[0]["content"] == "같이 보내요"


def photo_only(page, handlers):
    rows, photos = [SAMPLE[0]], []
    path = MESSAGES + "/21/photo"

    def upload(route):
        key = photo_key(route)
        photos.append(key)
        rows.append({**SAMPLE[2], "id": 21, "requestId": key, "kind": "PHOTO",
                     "content": None, "photoDeleteUntil": int(time.time() * 1000) + 1200000, "photo": {"url": path}})
        route.fulfill(json=rows[-1])

    handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    handlers["POST", ROOM + "/photos"] = upload
    text = enter(page, handlers, rows)
    page.locator('.composer input[type="file"]').set_input_files(IMAGE)
    expect(page.locator(".attachment")).to_be_visible()
    button(page, "메시지 보내기").click()
    expect(page.locator(".attachment")).to_have_count(0)
    expect(page.locator(".bubble img")).to_be_visible()
    expect(text).to_be_editable()
    assert len(photos) == 1
    page.locator(".bubble img").click(button="right")
    expect(item(page, "삭제하기")).to_be_visible()
    expect(item(page, "복사")).to_have_count(0)
    page.once("dialog", lambda d: d.dismiss())
    item(page, "삭제하기").click()
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(page.locator(".bubble img")).to_be_visible()


def leave_during_upload(page, handlers):
    pending, posts = [], []
    listing = DEMO["/api/chat/rooms/my/page?page=0&size=20"]["json"]
    other = {**DEMO[ROOM]["json"], "id": 6, "name": "다른 대화방"}
    handlers["GET", "/api/chat/rooms/my/page"] = lambda r: r.fulfill(json={
        **listing, "content": [DEMO[ROOM]["json"], other], "totalElements": 2,
    })
    handlers["GET", "/api/chat/rooms/6"] = lambda r: r.fulfill(json=other)
    handlers["GET", "/api/chat/rooms/6/messages"] = lambda r: r.fulfill(json=[])
    handlers["POST", ROOM + "/photos"] = pending.append
    handlers["POST", MESSAGES] = posts.append
    text = enter(page, handlers, [SAMPLE[1]])
    page.locator(".bubble").click(button="right")
    item(page, "답장하기").click()
    text.fill("다른 방으로 보내지 마세요")
    page.locator('.composer input[type="file"]').set_input_files(IMAGE)
    expect(page.locator(".attachment")).to_be_visible()
    with page.expect_request(BASE + ROOM + "/photos"):
        text.press("Enter")
    with page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + ROOM + "/photos"):
        if page.viewport_size["width"] < 700:
            page.locator("main a.back").click()
        else:
            page.locator('.roomrow[href="/chats/6"]').click()
    if page.viewport_size["width"] < 700:
        page.locator('.roomrow[href="/chats/6"]').click()
    expect(page).to_have_url(BASE + "/chats/6")
    expect(page.get_by_text("첫 메시지를 보내보세요.")).to_be_visible()
    pending[0].abort()
    expect(text).to_have_value("")
    expect(page.locator(".attachment, .reply-preview")).to_have_count(0)
    assert not posts


def paired_reply(page, handlers, removed=False):
    original = MESSAGES + "/11/photo"
    uploaded = MESSAGES + "/21/photo"
    rows = [{**SAMPLE[1], "kind": "PHOTO", "photo": {"url": original}}]
    events, pending = [], []

    def upload(route):
        events.append("photo")
        pending.append(route)

    def deliver(route):
        data = route.request.post_data_json
        events.append(data["content"])
        rows.append({**SAMPLE[2], **data, "id": 22})
        route.fulfill(json=rows[-1])

    for path in [original, uploaded]:
        handlers["GET", path] = lambda r: r.fulfill(path=IMAGE, content_type="image/jpeg")
    handlers["POST", ROOM + "/photos"] = upload
    handlers["POST", MESSAGES] = deliver
    text = enter(page, handlers, rows)
    page.locator(".bubble img").click(button="right")
    item(page, "답장하기").click()
    page.locator('.composer input[type="file"]').set_input_files(IMAGE)
    expect(page.locator(".attachment")).to_be_visible()
    expect(button(page, "메시지 보내기")).to_be_disabled()
    text.fill("제 사진도 보낼게요")
    if page.viewport_size["width"] == 320:
        page.set_viewport_size({"width": 320, "height": 303})
        expect(button(page, "메시지 보내기")).to_be_in_viewport(ratio=1)
        expect(text).to_be_in_viewport(ratio=1)
    with page.expect_request(BASE + ROOM + "/photos"):
        text.press("Enter")
    expect(button(page, "메시지 보내기")).to_be_disabled()
    text.press("Enter")
    assert events == ["photo"]
    rows.append({**SAMPLE[2], "id": 21, "kind": "PHOTO", "content": None,
                 "requestId": photo_key(pending[0]), "photo": {"url": uploaded}})
    if removed:
        rows[0] = {**rows[0], "photo": {"deletedAt": "2026-12-17T11:02:03"}, "revision": 1}
    pending[0].fulfill(json=rows[-1])
    if removed:
        expect(page.locator(".composer [role=alert]")).to_contain_text("사진은 보냈어요")
        expect(page.locator(".attachment, .reply-preview")).to_have_count(0)
        expect(text).to_have_value("제 사진도 보낼게요")
        assert events == ["photo"]
        text.press("Enter")
        expect(text).to_have_value("")
        assert events == ["photo", "제 사진도 보낼게요"]
        return
    expect(text).to_have_value("")
    expect(page.locator(".bubble blockquote")).to_have_text("사진이전 답장 · 원문 연결 없음")
    assert events == ["photo", "↪ 「사진」\n제 사진도 보낼게요"]
    assert not page.locator(".attachment, .reply-preview").count()


def deleted_during_upload(page, handlers):
    paired_reply(page, handlers, removed=True)


def deleted_during_lookup(page, handlers):
    # A late, pre-delete lookup must not authorize sending an obsolete quote.
    original = {**SAMPLE[1], "content": "인용할 내용", "revision": 0}
    rows, pending = [original], []
    text = enter(page, handlers, rows)
    handlers["GET", MESSAGES + "/lookup"] = lambda route: pending.append(route)
    button(page, "메시지 메뉴").press("Shift+F10")
    item(page, "답장하기").press("Enter")
    text.fill("내가 입력한 답장")
    page.locator('.composer input[type="file"]').set_input_files(IMAGE)
    expect(page.locator(".attachment img")).to_have_count(1)
    with page.expect_request(BASE + MESSAGES + "/lookup?ids=11"):
        text.press("Enter")
    rows[0] = {**original, "content": "삭제된 메시지", "contentDeletedAt": "2026-12-17T11:02:03", "revision": 1}
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble")).to_have_text("삭제된 메시지")
    expect(page.locator(".reply-preview")).to_have_count(0)
    pending[0].fulfill(json=[original])
    expect(page.locator(".composer [role=alert]")).to_contain_text("전송하지 않았어요")
    expect(text).to_have_value("내가 입력한 답장")
    expect(page.locator(".attachment img")).to_have_count(1)
    expect(button(page, "답장하기")).to_have_count(0)
    expect(button(page, "메시지 메뉴")).to_have_count(0)
    expect(page.locator("body")).not_to_contain_text("인용할 내용")


def stale_history(page, handlers):
    # Labels aren't deletion flags. A real tombstone from lookup, on the
    # other hand, must override a stale history and remove all reply actions.
    original = {**SAMPLE[1], "content": "삭제된 메시지", "revision": 0}
    text = enter(page, handlers, [original])
    page.locator(".bubble").click(button="right")
    item(page, "답장하기").click()
    text.fill("재시도")
    handlers["GET", MESSAGES + "/lookup"] = lambda route: route.fulfill(status=503, json={})
    text.press("Enter")
    expect(page.locator(".composer [role=alert]")).to_contain_text("확인하지 못했어요")
    expect(page.locator(".reply-preview")).to_be_visible()
    expect(text).to_have_value("재시도")
    removed = {**original, "contentDeletedAt": "2026-12-17T11:02:03", "revision": 1}
    handlers["GET", MESSAGES + "/lookup"] = lambda route: route.fulfill(json=[removed])
    with page.expect_response(BASE + MESSAGES):
        text.press("Enter")
    expect(page.locator(".composer [role=alert]")).to_contain_text("전송하지 않았어요")
    expect(page.locator(".reply-preview")).to_have_count(0)
    expect(text).to_have_value("재시도")
    expect(button(page, "답장하기")).to_have_count(0)
    expect(button(page, "메시지 메뉴")).to_have_count(0)
    page.locator(".bubble").click(button="right")
    expect(page.get_by_role("menu")).to_have_count(0)


run(menu_navigation, shared_reply, photo_reply, attachment_retry, photo_only, leave_during_upload,
    paired_reply, deleted_during_lookup, stale_history, deleted_during_upload)
