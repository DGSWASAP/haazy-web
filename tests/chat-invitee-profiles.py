"""Open a pending invitee's public profile from the real room information page."""
from isolated_web import BASE, DEMO, expect, login, run

ROOM = "/api/chat/rooms/5"
PATH = "/chats/5/members"
INVITES = ROOM + "/invitations"
BIG = 9007199254740993
FIRST = {"id": BIG, "nickname": "동명"}
SECOND = {"id": BIG + 1, "nickname": "동명"}
MEMBER = {"id": 102, "nickname": "참여자", "available": True}


def set_room(handlers, members, enabled=True):
    handlers["GET", ROOM] = lambda r: r.fulfill(json={
        **DEMO[ROOM]["json"], "kind": "GROUP", "members": members, "canInvite": enabled,
    })


def open_and_return(page, handlers):
    set_room(handlers, [MEMBER])
    handlers["GET", INVITES] = lambda r: r.fulfill(json=[FIRST, SECOND, FIRST, MEMBER])
    reads = []

    def load(route):
        reads.append(route.request.url)
        route.fulfill(json={
            **FIRST, "introduction": "초대받은 회원입니다.",
            "recruitingErrands": {"content": [], "page": 0, "size": 20, "totalPages": 0,
                                 "totalElements": 0, "hasNext": False},
        })

    handlers["GET", f"/api/users/{BIG}/profile"] = load
    login(page, "/chats/5")
    page.get_by_role("link", name="대화방 정보", exact=True).press("Enter")
    pending = page.get_by_role("link", name="초대 대기")
    expect(pending).to_have_count(2)
    expect(page.locator('main a[href="/members/102"]')).to_have_count(1)
    for person in (FIRST, SECOND):
        link = page.locator(f'main a[href="/members/{person["id"]}"]')
        expect(link).to_have_accessible_name(f'초대 대기 · 동명 · 회원 번호 {person["id"]}')
        assert link.evaluate("el => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().right <= innerWidth")
    assert not reads
    pending.first.press("Enter")
    expect(page).to_have_url(BASE + f"/members/{BIG}")
    expect(page.get_by_text("초대받은 회원입니다.")).to_be_visible()
    assert len(reads) == 1
    # The invitation was accepted while the profile was open.
    set_room(handlers, [MEMBER, {**FIRST, "available": True}])
    page.locator("main a.back").press("Enter")
    expect(page).to_have_url(BASE + PATH)
    expect(pending).to_have_count(1)
    expect(pending).to_have_attribute("href", f"/members/{BIG + 1}")
    expect(page.locator(f'main a[href="/members/{BIG}"]')).to_have_count(1)


def denied_profile(page, handlers):
    set_room(handlers, [MEMBER])
    handlers["GET", INVITES] = lambda r: r.fulfill(json=[FIRST])
    handlers["GET", f"/api/users/{BIG}/profile"] = lambda r: r.fulfill(status=403, json={})
    login(page, PATH)
    page.get_by_role("link", name="초대 대기 · 동명", exact=True).press("Enter")
    expect(page.locator("main [role=alert]")).to_be_visible()
    expect(page.locator("main .profilecard")).to_have_count(0)
    handlers["GET", INVITES] = lambda r: r.fulfill(status=405, json={})
    page.locator("main a.back").press("Enter")
    expect(page.get_by_text("이 서버에서는 전체 초대 대기 명단을 제공하지 않습니다.")).to_be_visible()
    expect(page.get_by_role("link", name="초대 대기")).to_have_count(0)


def cannot_invite(page, handlers):
    set_room(handlers, [MEMBER], enabled=False)
    requests = []
    handlers["GET", INVITES] = requests.append
    login(page, PATH)
    expect(page.locator('main a[href="/members/102"]')).to_be_visible()
    expect(page.get_by_role("heading", name="멤버 초대")).to_have_count(0)
    assert not requests


run(open_and_return, denied_profile, cannot_invite)
