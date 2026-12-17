"""Check the submitted chat targets in the local build. No backend or user account required."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ROOMS = "/api/chat/rooms"
ROOM = ROOMS + "/5"
PEOPLE = [{"id": i, "nickname": "동명" if i < 3 else f"합성 회원 {i}"} for i in range(1, 21)]


def search(page, handlers, path="/chats/new"):
    handlers["GET", ROOMS + "/candidates"] = lambda r: r.fulfill(json=PEOPLE)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, path)
    field(page, "회원 이름").fill("합성")
    button(page, "회원 검색").click()
    rows = page.locator("main .row").filter(has=page.locator("b"))
    expect(rows).to_have_count(len(PEOPLE))
    assert rows.first.inner_text() != rows.nth(1).inner_text()


def group(page, handlers):
    search(page, handlers)
    pending = []
    handlers["POST", ROOMS + "/by-members"] = pending.append
    button(page, "그룹 채팅").click()
    choices = button(page, "선택")
    chosen = page.locator("main .actions button")
    for i in range(19):
        choices.nth(i).click()
    expect(chosen).to_have_count(19)
    expect(choices.last).to_be_disabled()
    assert chosen.first.inner_text() != chosen.nth(1).inner_text()
    chosen.first.click()
    choices.last.click()
    field(page, "채팅방 이름").fill("합성 모임")
    button(page, "1:1 대화").press("Enter")
    expect(field(page, "채팅방 이름")).not_to_be_visible()
    button(page, "그룹 채팅").press("Enter")
    expect(field(page, "채팅방 이름")).to_have_value("합성 모임")
    with page.expect_request(BASE + ROOMS + "/by-members") as req:
        button(page, "그룹 만들기").click()
    assert req.value.post_data_json["participantIds"] == list(range(2, 21))
    assert req.value.post_data_json["name"] == "합성 모임"
    expect(chosen.first).to_be_disabled()
    expect(button(page, "1:1 대화")).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(chosen.last).to_be_enabled()
    button(page, "1:1 대화").click()
    expect(page.locator("main [role=alert]")).to_have_count(0)
    button(page, "그룹 채팅").click()
    expect(field(page, "채팅방 이름")).to_have_value("합성 모임")
    expect(chosen).to_have_count(19)
    handlers["POST", ROOMS + "/by-members"] = lambda r: r.fulfill(json=DEMO[ROOM]["json"])
    button(page, "그룹 만들기").click()
    expect(page).to_have_url(BASE + "/chats/5")
    expect(field(page, "메시지")).to_be_visible()


def selected_candidate(page, handlers):
    people = [{**person, "nickname": "책 읽는 동아리의 모임장 다온"} for person in PEOPLE[:2]]
    handlers["GET", ROOMS + "/candidates"] = lambda r: r.fulfill(json=people)
    login(page, "/chats/new")
    button(page, "그룹 채팅").press("Enter")
    query = field(page, "회원 이름")
    query.fill("다온")
    query.press("Enter")
    choice = button(page, "선택").first
    expect(choice).to_be_visible()
    assert choice.evaluate("""el => {
        const text = document.createRange();
        text.selectNodeContents(el);
        return text.getClientRects().length === 1;
    }""")
    choice.press("Enter")
    expect(choice).to_be_disabled()
    expect(choice).to_have_accessible_description("책 읽는 동아리의 모임장 다온 · 회원 번호 1 · 선택됨")
    expect(button(page, "선택").last).to_be_enabled()
    button(page, "1:1 대화").click()
    expect(choice).to_be_enabled()
    expect(page.locator("#candidate-1")).not_to_contain_text("선택됨")
    button(page, "그룹 채팅").click()
    expect(choice).to_be_disabled()
    button(page, "책 읽는 동아리의 모임장 다온 · 회원 번호 1 선택 취소").press("Enter")
    expect(choice).to_be_enabled()
    expect(page.locator("#candidate-1")).not_to_contain_text("선택됨")


def visible_error(page, action):
    alert = page.locator("main [role=alert]")
    expect(alert).to_be_visible()
    bounds = alert.bounding_box()
    dock = page.locator(".dock")
    limit = dock.bounding_box()["y"] if dock.is_visible() else page.viewport_size["height"]
    assert 0 <= bounds["y"] and bounds["y"] + bounds["height"] <= limit
    expect(action).to_be_in_viewport()
    expect(action).to_be_enabled()


def direct(page, handlers):
    search(page, handlers)
    pending = []
    handlers["POST", ROOMS + "/direct"] = pending.append
    field(page, "회원 이름").fill("")
    expect(button(page, "선택")).to_have_count(0)
    field(page, "회원 이름").fill("동명")
    button(page, "회원 검색").click()
    choice = button(page, "선택").nth(1)
    with page.expect_request(BASE + ROOMS + "/direct"):
        choice.click()
    pending.pop().fulfill(status=503, json={})
    visible_error(page, choice)
    expect(page.locator(".candidate").nth(1).get_by_role("alert")).to_be_visible()
    field(page, "회원 이름").fill("합성")
    expect(page.locator("main [role=alert]")).to_have_count(0)
    button(page, "회원 검색").click()
    expect(page.locator(".candidate").first).to_be_visible()
    expect(page.locator("main [role=alert]")).to_have_count(0)
    with page.expect_request(BASE + ROOMS + "/direct") as request:
        button(page, "선택").nth(1).click()
    assert request.value.post_data_json == {"recipientId": 2}
    expect(button(page, "그룹 채팅")).to_be_disabled()
    expect(button(page, "선택").first).to_be_disabled()
    pending.pop().fulfill(json={**DEMO[ROOM]["json"], "kind": "DIRECT", "members": [PEOPLE[1]]})
    expect(page).to_have_url(BASE + "/chats/5")


def invitation(page, handlers):
    path = ROOM + "/invitations"
    waiting = []
    handlers["GET", ROOM] = lambda r: r.fulfill(json={**DEMO[ROOM]["json"], "canInvite": True})
    handlers["GET", path] = lambda r: r.fulfill(json=waiting)
    handlers["POST", path] = lambda r: r.fulfill(status=503, json={})
    search(page, handlers, "/chats/5/members")
    send = button(page, "초대 보내기").first
    send.click()
    error = page.locator(".candidate [role=alert]")
    visible_error(page, send)
    rect = send.bounding_box()
    assert error.bounding_box()["y"] >= rect["y"] + rect["height"]
    handlers["POST", path] = lambda r: r.fulfill(json={"roomId": 5, "id": 10, "status": "PENDING"})
    waiting.append(PEOPLE[0])
    with page.expect_request(lambda r: r.method == "POST" and r.url == BASE + path):
        button(page, "초대 보내기").first.click()
    expect(page.get_by_text("초대 대기 · 동명", exact=True)).to_be_visible()
    expect(error).to_have_count(0)
    expect(button(page, "초대 보내기").first).to_be_disabled()
    expect(button(page, "초대 보내기").nth(1)).to_be_enabled()


def invitation_without_list(page, handlers):
    path = ROOM + "/invitations"
    sent = []
    handlers["GET", ROOM] = lambda r: r.fulfill(json={
        **DEMO[ROOM]["json"], "canInvite": True, "members": [PEOPLE[0]],
    })
    handlers["GET", path] = lambda r: r.fulfill(status=405, json={})
    handlers["POST", path] = sent.append
    search(page, handlers, "/chats/5/members")
    actions = button(page, "초대 보내기")
    expect(actions.first).to_be_disabled()
    expect(page.locator("#candidate-1")).to_contain_text("참여 중")
    with page.expect_request(BASE + path):
        actions.nth(1).click()
    field(page, "회원 이름").fill("동명")
    button(page, "회원 검색").click()
    expect(actions.nth(1)).to_be_disabled()
    invite = sent.pop()
    assert invite.request.post_data_json["recipientId"] == 2
    invite.fulfill(json={"id": 77, "roomId": 5, "status": "PENDING"})
    expect(page.locator("#candidate-2")).to_contain_text("초대 보냄")
    expect(actions.nth(1)).to_be_disabled()
    expect(actions.nth(2)).to_be_enabled()


def share_rooms(rooms):
    return lambda route: route.fulfill(json={
        "content": rooms, "page": 0, "size": 20, "hasNext": False,
        "totalPages": int(bool(rooms)), "totalElements": len(rooms),
    })


def share_long_names(page, handlers):
    prefix = "도서부 겨울방학 오프라인 독서 프로젝트 회의 · "
    rooms = [{**DEMO[ROOMS + "/" + i]["json"], "name": prefix + grade}
             for i, grade in (("1", "1학년"), ("5", "2학년"))]
    handlers["GET", ROOMS + "/my/page"] = share_rooms(rooms)
    login(page, "/community/1")
    button(page, "공유").click()
    target = page.get_by_role("combobox", name="공유할 대화방")
    for room in rooms:
        target.press("ArrowDown")
        expect(target).to_have_value(str(room["id"]))
        preview = page.locator(".share strong").filter(has_text=room["name"])
        expect(preview).to_be_visible()
        assert preview.evaluate("""el => {
            const box = el.getBoundingClientRect();
            return box.left >= 0 && box.right <= innerWidth;
        }""")
    target.press("Home")
    expect(target).to_have_value("")
    expect(page.locator(".share strong")).to_have_count(0)
    target.select_option(value="5")
    # A room that leaves the list must not be previewed if it later returns.
    for current in (rooms[:1], rooms):
        button(page, "공유").click()
        handlers["GET", ROOMS + "/my/page"] = share_rooms(current)
        button(page, "공유").click()
        expect(target.locator("option")).to_have_count(len(current) + 1)
        expect(target).to_have_value("")
        expect(page.locator(".share strong")).to_have_count(0)


def share_target(page, handlers):
    rooms = [{**DEMO[ROOMS + "/" + i]["json"], "name": "같은 이름"} for i in ("1", "5")]
    handlers["GET", ROOMS + "/my/page"] = share_rooms(rooms)
    login(page, "/community/1")
    button(page, "공유").click()
    target = page.locator('select[name="room"]')
    expect(target).to_have_value("")
    assert len(set(target.locator("option").all_inner_texts())) == 3
    button(page, "채팅으로 공유").click()
    assert not target.evaluate("e => e.validity.valid")
    pending = []
    handlers["POST", ROOM + "/messages"] = pending.append
    target.select_option(value="5")
    selected = target.locator("option:checked").inner_text()
    expect(page.locator(".share strong")).to_have_text(selected)
    with page.expect_request(BASE + ROOM + "/messages"):
        button(page, "채팅으로 공유").click()
    first = pending.pop()
    button(page, "공유").press("Enter")
    button(page, "공유").press("Enter")
    expect(target).to_be_disabled()
    first.fulfill(status=503, json={})
    expect(page.locator(".share [role=alert]")).to_be_visible()
    expect(target).to_have_value("5")
    expect(page.locator(".share strong")).to_have_text(selected)
    with page.expect_request(BASE + ROOM + "/messages"):
        button(page, "채팅으로 공유").click()
    retry = pending.pop()
    assert retry.request.post_data_json == first.request.post_data_json
    button(page, "공유").click()
    retry.fulfill(json={**retry.request.post_data_json, "chatRoomId": 5, "id": 42})
    button(page, "공유").click()
    expect(page.locator(".share [role=status] a")).to_have_attribute("href", "/chats/5")
    expect(page).to_have_url(BASE + "/community/1")


def manual_link(page, handlers):
    handlers["GET", ROOMS + "/my/page"] = share_rooms([])
    login(page, "/community/1")
    button(page, "공유").press("Enter")
    page.evaluate("""() => Object.defineProperty(navigator, "clipboard", { value: {
      writeText: async () => { throw new DOMException("Denied", "NotAllowedError") }
    }})""")
    button(page, "웹 링크 복사").press("Enter")
    link = field(page, "게시글 웹 링크")
    expect(link).to_have_value(BASE + "/community/1")
    expect(link).to_be_focused()
    assert link.evaluate("e => e.readOnly && e.selectionStart === 0 && e.selectionEnd === e.value.length")
    expect(page.locator(".share [role=status]")).to_contain_text("직접 복사")


run(group, selected_candidate, direct, invitation, invitation_without_list, share_long_names, share_target, manual_link)
