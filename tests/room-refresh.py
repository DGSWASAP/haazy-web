"""Check chat room refresh, inbox navigation and invitation state with local data."""
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ROOMS = "/api/chat/rooms/my/page"
LIST = DEMO[ROOMS + "?page=0&size=20"]["json"]


def room_prompt(page, handlers):
    if page.viewport_size["width"] == 320:
        page.set_viewport_size({"width": 1000, "height": 768})
    pending = []
    handlers["GET", ROOMS] = pending.append
    login(page, "/chats")
    prompt = page.locator(".pickroom h2")
    expect(page.locator(".roomlist [role=status]")).to_be_visible()
    empty = {**LIST, "content": [], "totalElements": 0, "totalPages": 0}
    if page.viewport_size["width"] < 1000:
        pending.pop().fulfill(json=empty)
        expect(page.locator(".roomlist")).to_contain_text("참여 중인 대화방이 없어요.")
        expect(prompt).to_have_count(0)
        return
    expect(prompt).to_have_text("대화방을 불러오고 있어요.")
    pending.pop().fulfill(status=503, json={})
    expect(prompt).to_have_text("목록에서 다시 시도해 주세요.")
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=LIST)
    button(page, "다시 시도").press("Enter")
    expect(prompt).to_have_text("대화방을 선택해 주세요.")
    field(page, "검색").fill("없는 대화방")
    expect(prompt).to_have_text("다른 검색어로 찾아보세요.")
    field(page, "검색").fill("")
    expect(prompt).to_have_text("대화방을 선택해 주세요.")
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=empty)
    page.get_by_role("link", name="새 대화 시작").press("Enter")
    expect(page).to_have_url(BASE + "/chats/new")
    page.go_back()
    expect(prompt).to_have_text("친구와 대화를 시작해 보세요.")
    expect(page.locator(".roomrow")).to_have_count(0)


def refresh(page, handlers):
    page.clock.install()
    current = {**LIST, "content": [{**LIST["content"][0], "id": i + 1, "name": "합성 방 " + str(i + 1)}
                                  for i in range(5)], "totalElements": 5}
    for room, content in zip(current["content"], [
        "책\nhaazyrn:///features/home/Home?postId=6",
        "볼펜\nhaazyrn:///features/lost-found/detail?id=3",
        "전달\nhaazyrn:///features/errand-detail?id=5",
        "다음 주에\n다시 만나요",
    ]):
        room["lastMessage"] = {"kind": "TEXT", "content": content}
    current["content"][-1]["lastMessage"] = {"kind": "PHOTO"}
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=current)
    login(page, "/chats")
    rooms = page.locator(".roomrow")
    expect(rooms).to_have_count(5)
    expect(rooms.locator(".rowbody small")).to_have_text([
        "커뮤니티 · 책", "분실물·습득물 · 볼펜", "심부름 · 전달", "다음 주에 다시 만나요", "사진",
    ])
    expect(rooms.first.locator(".roomavatar")).to_have_attribute("aria-hidden", "true")
    rooms.first.focus()
    pending = []
    handlers["GET", ROOMS] = pending.append
    with page.expect_request(BASE + ROOMS + "*"):
        page.clock.fast_forward(10001)
        page.clock.fast_forward(300)
    expect(rooms).to_have_count(5)
    expect(rooms.first).to_be_focused()
    pending.pop().fulfill(status=503, json={})
    expect(page.get_by_text("최신 목록을 불러오지 못했어요.")).to_be_visible()
    expect(rooms.first).to_be_focused()
    expect(rooms).to_have_count(5)
    handlers["GET", ROOMS] = lambda r: r.fulfill(status=403, json={})
    button(page, "다시 시도").click()
    expect(rooms).to_have_count(0)
    expect(page.locator(".roomlist [role=alert]")).to_be_visible()
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=current)
    button(page, "다시 시도").click()
    expect(rooms).to_have_count(5)
    if page.viewport_size["width"] > 1000:
        handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
        field(page, "검색").fill("합성 방 5")
        rooms.click()
        expect(page.locator(".bubble")).to_have_count(3)
        expect(field(page, "검색")).to_have_value("합성 방 5")
        page.go_back()
        expect(page).to_have_url(BASE + "/chats")
        expect(field(page, "검색")).to_have_value("합성 방 5")


def return_to_room_list(page, handlers):
    def listing(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        item = LIST["content"][0]
        rows = [{**item, "name": "작업 모임"}] if index else [
            {**item, "id": i + 10, "name": f"합성 방 {i}"} for i in range(20)]
        route.fulfill(json={**LIST, "content": rows, "page": index, "totalPages": 2,
                            "totalElements": 21, "hasNext": not index})

    handlers["GET", ROOMS] = listing
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats")
    button(page, "다음").press("Enter")
    row = page.get_by_role("link", name="작업 모임")
    expect(row).to_be_focused()
    field(page, "검색").fill("작업")
    for browser in [True, False]:
        row.press("Enter")
        expect(page.locator(".bubble")).to_have_count(3)
        if browser:
            page.go_back()
        elif page.viewport_size["width"] < 1000:
            page.get_by_role("link", name="돌아가기").click()
        expect(field(page, "검색")).to_have_value("작업")
        expect(page.locator(".roomlist .pager span")).to_have_text("2페이지")
        expect(row).to_be_visible()


def selected_room(page, handlers):
    path = "/api/chat/rooms/5/messages"
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    bubbles = page.locator(".bubble")
    expect(bubbles).to_have_count(3)
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    draft = field(page, "메시지")
    draft.fill("임시 작성")
    handlers["GET", path] = lambda r: r.fulfill(status=503, json={})
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    retry = button(page, "다시 확인")
    expect(retry).to_be_visible()
    expect(bubbles).to_have_count(3)
    expect(draft).to_have_value("임시 작성")
    handlers["GET", path] = lambda r: r.fulfill(status=403, json={})
    retry.click()
    expect(bubbles).to_have_count(0)
    expect(button(page, "메시지 보내기")).to_be_disabled()
    expect(page.locator(".composer input[type=file]")).to_be_disabled()
    expect(page.locator(".statuspill")).to_have_text("연결 중단")
    del handlers["GET", path]
    retry.click()
    expect(bubbles).to_have_count(3)
    expect(button(page, "메시지 보내기")).to_be_enabled()
    expect(draft).to_have_value("임시 작성")


def invitation(page, handlers):
    page.clock.install()
    inbox = "/api/users/me/notifications"
    invitation = "/api/chat/invitations/33"
    item = {"id": 33, "source": "EVENT", "type": "CHAT_INVITATION", "targetId": 5,
            "invitationStatus": "PENDING", "title": "합성 초대", "createdAt": "2026-12-12T07:00:00Z"}
    data = {"content": [item], "page": 0, "hasNext": False,
            "newUntil": page.evaluate("new Date(Date.now() + 15000).toISOString()")}
    reads = []
    sizes = []

    def fetch(route):
        sizes.append(int(parse_qs(urlsplit(route.request.url).query)["size"][0]))
        route.fulfill(json=data)

    def mark(route):
        reads.append(1)
        item["readAt"] = "2026-12-12T07:00:15Z"
        route.fulfill(status=204)

    def decline(route):
        item["invitationStatus"] = "DECLINED"
        route.fulfill(json={"id": 33, "roomId": 5, "status": "DECLINED"})

    handlers["GET", inbox] = fetch
    members = [{"id": 10, "nickname": "해"}, {"id": 11, "nickname": "해"}, {"id": 12, "nickname": "달"}]
    handlers["GET", invitation] = lambda r: r.fulfill(json={"roomName": "합성 모임", "members": members})
    handlers["PUT", inbox + "/EVENT/33/read"] = mark
    handlers["PUT", invitation + "/decision"] = decline
    login(page, "/inbox")
    row = page.locator(".inboxrow > .action button")
    expect(row).to_be_visible()
    dot = page.locator(".bell i")
    expect(dot).to_be_visible()
    bell = page.get_by_role("link", name="알림함 열기", exact=True)
    expect(bell).to_have_accessible_description("새 알림이 있어요.")
    assert sizes == [20]
    bell.focus()
    page.clock.fast_forward(16000)
    expect(dot).to_have_count(0)
    expect(bell).to_have_accessible_description("")
    expect(bell).to_be_focused()
    row.press("Enter")
    expect(button(page, "초대 수락")).to_be_visible()
    dialog = page.get_by_role("dialog", name="채팅 초대")
    names = dialog.get_by_role("list", name="채팅방 참여자").get_by_role("listitem")
    expect(names).to_have_text(["해 · 회원 번호 10", "해 · 회원 번호 11", "달"])
    expect(row).to_contain_text("읽음")
    page.keyboard.press("Escape")
    expect(row).to_be_focused()
    row.click()
    button(page, "초대 거절").click()
    expect(page.locator("dialog")).to_have_count(0)
    expect(row).to_be_focused()
    expect(row).to_contain_text("거절함")
    assert len(reads) == 1
    assert 1 not in sizes


def start_decision(page, handlers, members=None):
    inbox = "/api/users/me/notifications"
    invitation = "/api/chat/invitations/11"
    item = {"id": 11, "source": "EVENT", "type": "CHAT_INVITATION", "targetId": 5,
            "invitationStatus": "PENDING", "createdAt": "2026-12-12T07:00:00Z", "readAt": "2026-12-12T07:00:10Z"}
    pending = []
    handlers["GET", inbox] = lambda r: r.fulfill(json={"content": [item], "page": 0, "hasNext": False})
    handlers["GET", invitation] = lambda r: r.fulfill(json={"roomName": "합성 모임", "members": members or []})
    handlers["PUT", invitation + "/decision"] = pending.append
    login(page, "/inbox")
    row = page.locator(".inboxrow > .action button")
    row.click()
    with page.expect_request(BASE + invitation + "/decision"):
        button(page, "초대 수락").click()
    return row, pending, item


def pending_decision(page, handlers):
    row, pending, _ = start_decision(page, handlers)
    page.keyboard.press("Escape")
    expect(row).to_be_focused()
    expect(row).to_contain_text("처리 중")
    row.press("Enter")
    expect(page.locator("dialog")).to_have_count(0)
    assert len(pending) == 1
    pending.pop().fulfill(json={"id": 11, "roomId": 5, "status": "ACCEPTED"})
    expect(row).to_contain_text("수락함")
    expect(page).to_have_url(BASE + "/inbox")


def failed_invitation(page, handlers):
    members = [{"id": i, "nickname": f"독서 동아리 행사 진행 {i}조"} for i in range(1, 20)]
    row, pending, item = start_decision(page, handlers, members)
    accept = button(page, "초대 수락")
    expect(accept).to_be_disabled()
    expect(accept).to_be_focused()
    page.keyboard.press("Enter")
    pending.pop().fulfill(status=503, json={})
    expect(accept).to_be_enabled()
    expect(accept).to_be_focused()
    dialog = page.get_by_role("dialog", name="채팅 초대")
    expect(dialog.get_by_role("alert")).to_be_in_viewport(ratio=1)
    expect(accept).to_be_in_viewport(ratio=1)
    assert not pending
    decisions = []

    def decide(route):
        status = route.request.post_data_json["status"]
        decisions.append(status)
        item["invitationStatus"] = status
        route.fulfill(json={"id": 11, "roomId": 5, "status": status})

    handlers["PUT", "/api/chat/invitations/11/decision"] = decide
    page.keyboard.press("Tab")
    expect(button(page, "초대 거절")).to_be_focused()
    page.keyboard.press("Enter")
    expect(dialog).to_have_count(0)
    expect(row).to_be_focused()
    expect(row).to_contain_text("거절함")
    assert decisions == ["DECLINED"]


def changed_invitation(page, handlers):
    row, pending, item = start_decision(page, handlers)
    pending.pop().fulfill(status=503, json={})
    expect(button(page, "초대 수락")).to_be_enabled()
    with page.expect_request(BASE + "/api/chat/invitations/11/decision"):
        button(page, "초대 수락").press("Enter")
    inbox = "/api/users/me/notifications"
    valid = handlers["GET", inbox]
    handlers["GET", inbox] = lambda r: r.fulfill(status=503, json={})
    pending.pop().fulfill(status=409, json={"code": "CHAT_INVITATION_CONFLICT"})
    expect(page.locator("dialog")).to_have_count(0)
    expect(row).to_contain_text("상태 확인 필요")
    expect(row).to_be_disabled()
    row.press("Enter")
    expect(page.locator("dialog")).to_have_count(0)
    item["invitationStatus"] = "DECLINED"
    handlers["GET", inbox] = valid
    button(page, "다시 시도").click()
    expect(row).to_contain_text("거절함")
    assert not pending


def same_day_inbox(page, handlers):
    inbox = "/api/users/me/notifications"
    items = DEMO[inbox + "?page=0&size=20"]["json"]["content"]
    login(page, "/")
    page.get_by_role("link", name="알림함 열기").press("Enter")
    rows = page.locator(".inboxrow [data-page-item]")
    expect(rows).to_have_count(len(items))
    for i in (0, 2):
        pair = [rows.nth(i), rows.nth(i + 1)]
        assert pair[0].inner_text() != pair[1].inner_text()
        for j, row in enumerate(pair):
            expect(row).to_have_accessible_name(re.compile(r"\d{2}:\d{2}.*읽지 않음"))
            expect(row.locator("time")).to_have_attribute("datetime", items[i + j]["createdAt"])
    expect(rows.last).to_contain_text(items[-1]["title"])


def return_to_inbox(page, handlers):
    def read(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        item = {"id": n + 1, "type": "NOTICE", "source": "NOTICE", "targetId": 1,
                "createdAt": "2026-12-12T07:00:00Z", "readAt": "2026-12-12T07:00:10Z"}
        route.fulfill(json={"page": n, "hasNext": n == 0, "content": [item]})

    handlers["GET", "/api/users/me/notifications"] = read
    login(page, "/inbox")
    button(page, "다음").press("Enter")
    expect(page.locator(".inboxrow button")).to_be_focused()
    for use_browser in (False, True):
        expect(page.locator(".pager span")).to_have_text("2페이지")
        page.locator(".inboxrow button").press("Enter")
        back = page.locator("main a.back")
        expect(back).to_be_visible()
        expect(page).to_have_url(BASE + "/notices/1")
        if use_browser:
            page.go_back()
        else:
            back.press("Enter")
        expect(page).to_have_url(BASE + "/inbox")
        expect(page.locator(".pager span")).to_have_text("2페이지")


def mark_failure(page, handlers):
    inbox = "/api/users/me/notifications"
    item = {"id": 8, "source": "NOTICE", "type": "NOTICE", "targetId": 1,
            "title": "합성 공지", "createdAt": "2026-12-12T07:00:00Z"}
    handlers["GET", inbox] = lambda r: r.fulfill(json={"page": 0, "content": [item], "hasNext": False})
    mark = inbox + "/NOTICE/8/read"
    handlers["PUT", mark] = lambda r: r.fulfill(status=503, json={})
    login(page, "/inbox")
    row = page.locator(".inboxrow button")
    row.click()
    expect(page).to_have_url(BASE + "/notices/1")
    expect(page.locator("main .chatnotice")).to_contain_text("읽음 표시를 저장하지 못했어요")
    button(page, "안내 닫기").press("Enter")
    expect(page.locator(".sr[role=status]")).to_be_empty()
    page.locator("main a.back").press("Enter")
    expect(row).to_contain_text("읽지 않음")
    handlers["PUT", mark] = lambda r: r.fulfill(status=403, json={})
    row.press("Enter")
    expect(page.locator(".inboxrow [role=alert]")).to_be_visible()
    expect(page).to_have_url(BASE + "/inbox")


run(room_prompt, refresh, return_to_room_list, selected_room, invitation, pending_decision,
    failed_invitation, changed_invitation, same_day_inbox, return_to_inbox, mark_failure)
