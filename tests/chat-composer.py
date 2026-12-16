"""Check mobile taps, keyboard input and the layout switch using local synthetic chats."""
from pathlib import Path

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"


def start(page, handlers):
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".bubble")).to_have_count(3)


def activate(page, target):
    if page.viewport_size["width"] < 700:
        target.tap()
    else:
        target.click()


def send_text(page, handlers):
    sent = []
    messages = list(DEMO[MESSAGES]["json"])

    def post(route):
        data = route.request.post_data_json
        sent.append(data["requestId"])
        # The first message reached the server but the response was lost.
        if data["requestId"] not in sent[:-1]:
            messages.append({**messages[-1], **data, "id": messages[-1]["id"] + 1})
        if len(sent) == 1:
            return route.fulfill(status=503, json={})
        route.fulfill(json=messages[-1])

    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=messages)
    handlers["POST", MESSAGES] = post
    start(page, handlers)
    text = field(page, "메시지")
    send = button(page, "메시지 보내기")
    query = field(page, "대화 내용 검색")
    query.fill("다른 단어 검색")
    text.fill("보내기")
    page.locator(".messages").focus()
    activate(page, send)
    expect(page.locator(".composer [role=alert]")).to_be_visible()
    expect(text).to_have_value("보내기")
    expect(query).to_have_value("다른 단어 검색")
    page.locator(".composer input[type=file]").set_input_files(next((ROOT / "demo/media").glob("*.jpg")))
    activate(page, page.locator(".composer button[type=button]"))
    expect(text).to_have_value("보내기")
    activate(page, send)
    expect(page.locator(".bubble")).to_have_count(4)
    expect(query).to_have_value("")
    expect(page.locator(".chatbox [aria-live=polite]")).to_be_empty()
    expect(page.locator(".bubble").last).to_be_in_viewport()
    assert len(sent) == 2 and sent[0] == sent[1]
    text.fill("키보드")
    text.press("Enter")
    expect(page.locator(".bubble")).to_have_count(5)
    expect(text).to_be_focused()
    page.keyboard.insert_text("다음 입력")
    expect(text).to_have_value("다음 입력")


def attach_and_resize(page, handlers):
    start(page, handlers)
    viewport = page.viewport_size
    text = field(page, "메시지")
    query = field(page, "대화 내용 검색")
    text.fill("사진 뒤에 보낼 메시지")
    query.fill("채팅")
    page.set_viewport_size({"width": 1440 if viewport["width"] < 700 else 320, "height": 650})
    if viewport["width"] < 700:
        expect(page.locator(".roomrail")).to_be_visible()
    else:
        expect(page.locator(".roomrail")).to_have_count(0)
    expect(text).to_have_value("사진 뒤에 보낼 메시지")
    expect(query).to_have_value("채팅")
    page.set_viewport_size(viewport)
    query.fill("")
    with page.expect_file_chooser() as picker:
        activate(page, page.locator(".composer input[type=file]"))
    photo = next((ROOT / "demo/media").glob("*.jpg"))
    picker.value.set_files(photo)
    pick = page.locator(".composer input[type=file]")
    expect(pick).to_have_accessible_description(photo.name + " 첨부 대기")
    remove = page.locator(".composer button[type=button]")
    expect(remove).to_be_enabled()
    pending = []
    handlers["POST", ROOM + "/photos"] = pending.append
    with page.expect_request(BASE + ROOM + "/photos"):
        activate(page, button(page, "메시지 보내기"))
    expect(remove).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(remove).to_be_enabled()
    activate(page, remove)
    expect(pick).to_be_focused()
    expect(pick).to_have_accessible_description("")
    expect(text).to_have_value("사진 뒤에 보낼 메시지")


def replace_photo(page, handlers):
    start(page, handlers)
    image = next((ROOT / "demo/media").glob("*.jpg"))
    picker = page.locator(".composer input[type=file]")
    send = button(page, "메시지 보내기")
    text = field(page, "메시지")
    picker.set_input_files(image)
    expect(send).to_be_enabled()
    picker.set_input_files({"name": "partial.jpg", "mimeType": "image/jpeg", "buffer": image.read_bytes()[:20]})
    expect(page.locator(".composer [role=alert]")).to_contain_text("사진을 열 수 없어요")
    expect(page.locator(".composer button[type=button]")).to_have_count(0)
    expect(send).to_be_disabled()
    expect(text).to_be_editable()
    text.fill("보낼 글")
    picker.set_input_files(image)
    expect(page.locator(".composer [role=alert]")).to_have_count(0)
    picker.set_input_files({"name": "empty.png", "mimeType": "image/png", "buffer": b""})
    expect(page.locator(".composer [role=alert]")).to_be_visible()
    expect(text).to_be_editable()
    expect(text).to_have_value("보낼 글")


def room_retry(page, handlers):
    handlers["GET", ROOM] = lambda r: r.fulfill(status=503, json={})
    start(page, handlers)
    field(page, "메시지").fill("입력 보존")
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "name": "모임" * 50})
    button(page, "다시 시도").click()
    expect(page.get_by_role("heading", name="모임" * 50)).to_be_visible()
    expect(field(page, "메시지")).to_have_value("입력 보존")
    if page.viewport_size["width"] < 700:
        page.set_viewport_size({"width": 320, "height": 303})
        expect(page.locator(".dock")).to_be_hidden()
        expect(page.locator(".composer")).to_be_in_viewport(ratio=1)
        assert page.locator(".messages").bounding_box()["height"] > 0


def confirmed_send(page, handlers):
    pending = []
    messages = list(DEMO[MESSAGES]["json"])

    def post(route):
        messages.append({**messages[-1], **route.request.post_data_json, "id": 13})
        route.fulfill(json=messages[-1])

    handlers["POST", MESSAGES] = post
    start(page, handlers)
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    handlers["GET", MESSAGES] = pending.append
    with page.expect_request(BASE + MESSAGES):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    text = field(page, "메시지")
    text.fill("전송 완료")
    text.press("Enter")
    sent = page.get_by_text("전송 완료", exact=True)
    expect(sent).to_be_visible()
    handlers["GET", MESSAGES] = lambda r: r.fulfill(status=503, json={})
    pending.pop().fulfill(json=messages[:-1])
    expect(button(page, "다시 확인")).to_be_visible()
    expect(sent).to_be_visible()
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=messages)
    button(page, "다시 확인").click()
    expect(button(page, "다시 확인")).to_have_count(0)
    expect(sent).to_have_count(1)
    assert len(messages) == 4


def reveal_latest(page, handlers):
    messages = [{"id": i, "chatRoomId": 5, "content": f"이전 대화 {i}"} for i in range(1, 26)]
    reads = []

    def mark(route):
        reads.append(route.request.post_data_json["lastReadMessageId"])
        if len(reads) == 1:
            return route.fulfill(status=503, json={})
        route.fulfill(status=204)

    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "lastReadMessageId": 25})
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=messages)
    handlers["PUT", ROOM + "/read"] = mark
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    query = field(page, "대화 내용 검색")
    query.fill("이전 대화")
    box = page.get_by_role("region", name="대화 내용")
    announcement = page.locator(".chatbox [aria-live=polite]")
    expect(announcement).to_be_empty()
    box.press("Home")
    expect(page.locator(".bubble").first).to_be_in_viewport()
    messages.append({"id": 26, "chatRoomId": 5, "content": "지금 도착"})
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    jump = button(page, "새 메시지 보기 ↓")
    expect(jump).to_be_visible()
    expect(announcement).to_have_text("새 메시지 1개가 도착했어요.")
    expect(box).to_be_focused()
    expect(query).to_have_value("이전 대화")
    assert not reads
    photo = next((ROOT / "demo/media").glob("*.jpg"))
    page.locator(".composer input[type=file]").set_input_files({
        "name": "긴사진이름" * 10 + ".jpg", "mimeType": "image/jpeg", "buffer": photo.read_bytes(),
    })
    cancel = page.locator(".composer button[type=button]")
    expect(cancel).to_be_enabled()
    expect(cancel.get_by_text("×", exact=True)).to_be_in_viewport()
    assert jump.bounding_box()["y"] + jump.bounding_box()["height"] <= cancel.bounding_box()["y"]
    if page.viewport_size["width"] < 700:
        original = page.viewport_size
        page.set_viewport_size({"width": 320, "height": 303})
        expect(page.locator(".dock")).to_be_hidden()
        expect(cancel).to_be_in_viewport(ratio=1)
        expect(button(page, "메시지 보내기")).to_be_in_viewport(ratio=1)
        page.set_viewport_size(original)
    activate(page, cancel)
    expect(cancel).to_have_count(0)
    jump.press("Enter")
    expect(box).to_be_focused()
    expect(query).to_have_value("")
    expect(page.get_by_text("지금 도착", exact=True)).to_be_in_viewport()
    retry = button(page, "읽음 다시 시도")
    expect(retry).to_be_visible()
    assert reads == [26]
    with page.expect_response(BASE + ROOM + "/read"):
        retry.click()
    expect(retry).to_have_count(0)
    assert reads == [26, 26]


def chat_search(page, handlers):
    rooms = "/api/chat/rooms/my/page"
    sample = DEMO[rooms + "?page=0&size=20"]["json"]
    current = {**sample["content"][0], "name": "👩‍💻 Haazy 프로젝트"}
    handlers["GET", rooms] = lambda r: r.fulfill(json={**sample, "content": [current]})
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    texts = ["Haazy UI 작업", "회의 준비", "행사 자료\nhaazyrn:///features/home/Home?postId=6"]
    messages = [{**m, "kind": "TEXT", "content": text} for m, text in zip(DEMO[MESSAGES]["json"], texts)]
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=messages)
    login(page, "/chats")
    field(page, "검색").fill("  haaZY ")
    expect(page.locator(".roomavatar")).to_have_text("👩‍💻")
    page.locator(".roomrow").click()
    query = field(page, "대화 내용 검색")
    query.fill(" haazy ui  ")
    expect(page.locator(".bubble")).to_have_text(["Haazy UI 작업"])
    query.fill(" ")
    expect(page.locator(".bubble")).to_have_count(3)
    query.fill("postId")
    expect(page.locator(".messages")).to_contain_text("검색 결과가 없어요.")
    query.fill("  자료 ")
    shared = page.locator(".bubble a")
    expect(shared).to_have_attribute("href", "/community/6")
    for browser_back in [False, True]:
        shared.press("Enter")
        expect(page).to_have_url(BASE + "/community/6")
        back = page.locator("main a.back")
        expect(back).to_be_visible()
        if browser_back:
            page.go_back()
        else:
            back.press("Enter")
        expect(page).to_have_url(BASE + "/chats/5")
        expect(query).to_have_value("  자료 ")
        expect(page.locator(".bubble")).to_have_count(1)
        assert "자료" not in page.evaluate("JSON.stringify(history.state)")


def long_room_title(page, handlers):
    rooms = "/api/chat/rooms/my/page"
    sample = DEMO[rooms + "?page=0&size=20"]["json"]
    name = "겨울방학 독서 프로젝트 도서 선정 및 동아리 행사 준비를 위한 모임 " * 2 + "결과 발표"
    handlers["GET", rooms] = lambda r: r.fulfill(json={
        **sample, "content": [{**sample["content"][0], "name": name}],
    })
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "name": name})
    handlers["GET", ROOM + "/invitations"] = lambda r: r.fulfill(json=[])
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    if page.viewport_size["width"] >= 1000:
        page.set_viewport_size({"width": 1000, "height": 768})
    login(page, "/chats")
    row = page.get_by_role("link", name=name)
    expect(row).to_be_visible()
    assert row.locator("strong").evaluate(
        "el => el.clientHeight <= 2 * parseFloat(getComputedStyle(el).lineHeight) + 1"
    )
    row.press("Enter")
    expect(page.locator(".bubble")).to_have_count(3)
    expect(page.get_by_role("heading", name=name)).to_be_visible()
    info = page.get_by_role("link", name="대화방 정보")
    assert info.evaluate("""el => {
        const text = document.createRange();
        text.selectNodeContents(el.lastChild);
        return text.getClientRects().length === 1;
    }""")
    info.press("Enter")
    full = page.get_by_role("heading", name=name)
    expect(full).to_be_visible()
    assert full.evaluate("el => el.scrollHeight <= el.clientHeight + 2 && el.scrollWidth <= el.clientWidth")


def fit_composer(page, handlers):
    start(page, handlers)
    message = field(page, "메시지")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    message.fill("이번 주 독서모임")
    # Exercise both single-column layouts and the first two-column width.
    for width, height in [(768, 680), (768, 390), (901, 690), (901, 390), (1000, 680), (1000, 390), (1000, 690)]:
        page.set_viewport_size({"width": width, "height": height})
        dock = page.locator(".dock")
        if height == 390:
            expect(page.locator("html")).to_have_attribute("data-compact-chat", "")
            expect(dock).to_be_hidden()
        else:
            expect(page.locator("html")).not_to_have_attribute("data-compact-chat", "")
            if width <= 900:
                expect(dock).to_be_visible()
        end = dock.bounding_box()["y"] if dock.is_visible() else height
        composer = page.locator(".composer").bounding_box()
        assert composer["y"] + composer["height"] <= end, (width, height, composer, end)
        assert page.locator(".messages").bounding_box()["height"] >= 80
        expect(message).to_have_value("이번 주 독서모임")
        expect(message).to_be_focused()


def report_context(page, handlers):
    if page.viewport_size["width"] == 390:
        page.set_viewport_size({"width": 640, "height": 360})
    start(page, handlers)
    message = page.locator(".msg:not(.mine)")
    report = message.get_by_role("link", name="신고")
    page.locator(".messages").press("Tab")
    mine = page.locator(".msg.mine").first.get_by_role("button", name="메시지 복사")
    expect(mine).to_be_focused()
    mine.press("Tab")
    profile = message.get_by_role("button", name="프로필 보기")
    expect(profile).to_be_focused()
    profile.press("Tab")
    expect(report).to_be_focused()
    assert message.evaluate("""el => {
        const box = el.getBoundingClientRect(), list = el.closest(".messages").getBoundingClientRect();
        return box.top >= list.top - 1 && box.bottom <= list.bottom + 1;
    }""")
    sender = message.locator("small").inner_text()
    expect(report).to_have_accessible_name(sender + "님의 메시지 신고")
    expect(report).to_have_accessible_description(message.locator(".bubble").inner_text())
    report.press("Tab")
    copy = message.get_by_role("button", name="메시지 복사")
    expect(copy).to_be_focused()
    expect(copy).to_have_accessible_description(message.locator(".bubble").inner_text())
    copy.press("Shift+Tab")
    expect(report).to_be_focused()
    report.press("Enter")
    expect(page.get_by_role("combobox", name="대상 유형")).to_have_value("CHAT_MESSAGE")
    expect(field(page, "대상 번호")).to_have_value(str(DEMO[MESSAGES]["json"][1]["id"]))
    form = page.url
    back = page.locator("main a.back")
    expect(back).to_have_attribute("href", "/chats/5")
    back.press("Enter")
    expect(page).to_have_url(BASE + "/chats/5")
    expect(report).to_be_visible()
    page.go_forward()
    expect(page).to_have_url(form)
    # A separately opened report has no preceding chat entry.
    page.goto(BASE + "/me/report?type=CHAT_MESSAGE&id=99")
    expect(back).to_have_attribute("href", "/me/reports")


def open_photo(page, handlers):
    rows = list(DEMO[MESSAGES]["json"])
    src = MESSAGES + f"/{rows[-1]['id']}/photo"
    rows[-1] = {**rows[-1], "kind": "PHOTO", "photo": {"url": src}, "content": None}
    photo = DEMO["/community/posts/6/photos/6"]
    handlers["GET", MESSAGES] = lambda r: r.fulfill(json=rows)
    handlers["GET", src] = lambda r: r.fulfill(
        path=ROOT / "demo/media" / Path(photo["media"]).name, content_type=photo["type"]
    )
    if page.viewport_size["width"] == 390:
        page.set_viewport_size({"width": 768, "height": 390})
    start(page, handlers)
    image = button(page, "채팅 사진 크게 보기")
    save = page.get_by_role("link", name="사진 저장")
    page.wait_for_function("() => document.querySelector('.bubble img')?.naturalHeight")
    save.press("Shift+Tab")
    expect(image).to_be_focused()
    assert image.evaluate("""el => {
        const list = el.closest(".messages").getBoundingClientRect(), r = el.getBoundingClientRect();
        return el.getClientRects().length === 1 && r.top >= list.top + 4 && r.bottom <= list.bottom - 4;
    }""")
    photo_url = image.locator("img").get_attribute("src")
    height = image.bounding_box()["height"]
    scroll = page.locator(".messages").evaluate("el => el.scrollTop")
    image.press("Enter")
    viewer = page.get_by_role("dialog", name="채팅 사진 크게 보기")
    large = viewer.get_by_role("img", name="채팅 사진")
    expect(large).to_have_attribute("src", photo_url)
    large.evaluate("img => img.decode()")
    expect(large).to_be_in_viewport(ratio=1)
    assert large.bounding_box()["height"] > height
    assert len(page.context.pages) == 1
    close = button(viewer, "사진 닫기")
    expect(close).to_be_focused()
    assert viewer.evaluate("""el => {
        const x = el.querySelector('button').getBoundingClientRect();
        const photo = el.querySelector('img').getBoundingClientRect();
        return x.top >= 0 && x.top < 40 && x.right <= innerWidth && innerWidth - x.right < 40 &&
            (x.bottom <= photo.top || x.left >= photo.right);
    }""")
    activate(page, large)
    expect(viewer).to_be_visible()
    activate(page, close)
    expect(viewer).to_have_count(0)
    expect(image).to_be_focused()
    assert abs(page.locator(".messages").evaluate("el => el.scrollTop") - scroll) <= 1
    page.keyboard.press("Tab")
    expect(save).to_be_focused()
    expect(save).to_have_attribute("download", "haazy-photo.jpg")
    expect(save).to_have_attribute("href", photo_url)


run(send_text, attach_and_resize, replace_photo, room_retry, reveal_latest, confirmed_send, chat_search,
    long_room_title, fit_composer, open_photo, report_context)
