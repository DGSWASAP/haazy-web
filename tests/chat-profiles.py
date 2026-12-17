"""Open a chat from the list and inspect public sender profiles without leaving it."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
LIST = "/api/chat/rooms/my/page"
PEERS = [
    {"id": "9007199254740992", "nickname": "하늘", "avatarId": "star", "available": True},
    {"id": "9007199254740993", "nickname": "하늘", "avatarId": "heart", "available": True},
    {"id": "73", "nickname": "🌱새싹", "avatarId": "default", "available": True},
]


def message(number, peer):
    return {"id": number, "chatRoomId": 5, "senderId": peer["id"], "senderNickname": peer["nickname"],
            "senderAvatarId": peer["avatarId"], "senderAvailable": True,
            "createdAt": "2026-12-17T11:00:00", "content": f"대화 {number}"}


def profile_path(peer):
    return f"/api/users/{peer['id']}/profile"


def profile(peer):
    return {**peer, "grade": "BRONZE", "introduction": "반가워요!",
            "recruitingErrands": {"content": [], "page": 0, "size": 1, "totalElements": 0,
                                  "totalPages": 0, "hasNext": False}}


def enter(page, handlers, rows):
    room = {**DEMO[ROOM]["json"], "name": "독서 모임", "members": PEERS, "kind": "GROUP",
            "lastReadMessageId": rows[-1]["id"]}
    handlers["GET", LIST] = lambda r: r.fulfill(json={
        **DEMO[LIST + "?page=0&size=20"]["json"], "content": [room], "totalElements": 1,
    })
    handlers["GET", ROOM] = lambda r: r.fulfill(json=room)
    handlers["GET", ROOM + "/messages"] = lambda r: r.fulfill(json=rows)
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats")
    page.locator(".roomrow").click()
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_count(len(rows))


def senders(page, handlers):
    rows = [
        message(1, PEERS[0]), message(2, PEERS[1]), message(3, PEERS[2]),
        {**message(4, PEERS[2]), "senderAvatarId": "unknown", "createdAt": "2026-12-17T11:03:01"},
        {**message(5, PEERS[0]), "senderAvailable": False},
        {"id": 6, "chatRoomId": 5, "content": "알 수 없는 발신자"},
        message(7, DEMO[PROFILE]["json"]),
    ]
    enter(page, handlers, rows)
    incoming = page.locator(".msg:not(.mine)")
    expect(incoming.locator(".sender-button")).to_have_count(4)
    expect(incoming.locator(".avatar")).to_have_text(["★", "♥", "🌱", "🌱", "", ""])
    expect(incoming.locator("small")).to_have_text([
        "하늘 · 회원 번호 " + PEERS[0]["id"], "하늘 · 회원 번호 " + PEERS[1]["id"],
        "🌱새싹", "🌱새싹", "탈퇴한 사용자", "발신자 정보 없음",
    ])
    expect(page.locator(".msg.mine .sender-avatar")).to_have_count(0)
    assert incoming.evaluate_all("""rows => rows.every(row => {
        const avatar = row.querySelector('.avatar').getBoundingClientRect();
        const name = row.querySelector('small').getBoundingClientRect();
        const bubble = row.querySelector('.bubble').getBoundingClientRect();
        return avatar.width >= 40 && avatar.right < name.left && avatar.right < bubble.left
            && Math.abs(name.left - bubble.left) < 1 && name.bottom <= bubble.top;
    })""")
    assert page.locator(".messages").evaluate("e => e.scrollWidth <= e.clientWidth")
    field(page, "대화 내용 검색").fill("대화 2")
    expect(incoming.locator(".avatar")).to_have_text("♥")
    expect(incoming.locator("small")).to_have_text("하늘 · 회원 번호 " + PEERS[1]["id"])


def preview(page, handlers):
    reads = []

    def load(route):
        reads.append(route.request.url)
        route.fulfill(json=profile(PEERS[1]))

    handlers["GET", profile_path(PEERS[1])] = load
    enter(page, handlers, [message(1, PEERS[0]), message(2, PEERS[1])])
    draft = field(page, "메시지")
    draft.fill("보내기 전 초안")
    image = next((ROOT / "demo/media").glob("*.jpg"))
    picker = page.locator(".composer input[type=file]")
    picker.set_input_files(image)
    expect(picker).to_have_accessible_description("사진 1장 첨부 대기")
    assert not reads
    target = page.locator(".msg").last.get_by_role("button", name="프로필 보기")
    if page.viewport_size["width"] < 700:
        target.tap()
    else:
        target.press("Enter")
    dialog = page.get_by_role("dialog", name="회원 프로필")
    expect(dialog).to_be_visible()
    expect(dialog.locator(".avatar")).to_have_text("♥")
    expect(dialog).to_contain_text("반가워요!")
    assert len(reads) == 1
    expect(page).to_have_url(BASE + "/chats/5")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(target).to_be_focused()
    expect(draft).to_have_value("보내기 전 초안")
    expect(picker).to_have_accessible_description("사진 1장 첨부 대기")


def retry(page, handlers):
    handlers["GET", profile_path(PEERS[2])] = lambda r: r.fulfill(status=503, json={})
    enter(page, handlers, [message(1, PEERS[2])])
    target = button(page, "🌱새싹님 프로필 보기")
    target.press("Enter")
    dialog = page.get_by_role("dialog", name="회원 프로필")
    expect(dialog.get_by_role("alert")).to_be_visible()
    handlers["GET", profile_path(PEERS[2])] = lambda r: r.fulfill(json=profile(PEERS[2]))
    button(dialog, "다시 시도").press("Enter")
    expect(dialog).to_contain_text("반가워요!")
    button(dialog, "프로필 닫기").click()
    expect(target).to_be_focused()
    expect(page.locator(".bubble")).to_have_text("대화 1")


def switch_profile(page, handlers):
    pending = []
    handlers["GET", profile_path(PEERS[0])] = pending.append
    handlers["GET", profile_path(PEERS[1])] = lambda r: r.fulfill(json={
        **profile(PEERS[1]), "introduction": "긴소개" * 160,
    })
    rows = [message(1, PEERS[0]), message(2, PEERS[1])]
    enter(page, handlers, rows)
    buttons = page.locator(".sender-button")
    with page.expect_request(lambda r: r.url.startswith(BASE + profile_path(PEERS[0]))):
        buttons.first.press("Enter")
    dialog = page.get_by_role("dialog", name="회원 프로필")
    expect(dialog.get_by_role("status")).to_be_visible()
    page.keyboard.press("Escape")
    buttons.last.press("Enter")
    expect(dialog.locator(".avatar")).to_have_text("♥")
    pending.pop().fulfill(json=profile(PEERS[0]))
    expect(dialog.locator("p")).to_have_text("긴소개" * 160)
    expect(button(dialog, "프로필 닫기")).to_be_in_viewport(ratio=1)
    assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")

    # A refresh can mark a member unavailable while their profile is open.
    rows[1] = {**rows[1], "senderAvailable": False}
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(dialog).to_have_count(0)
    expect(buttons).to_have_count(1)
    expect(page.locator(".msg").last.locator("small")).to_have_text("탈퇴한 사용자")


run(senders, preview, retry, switch_profile)
