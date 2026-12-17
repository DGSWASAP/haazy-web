"""Only mocked responses on the isolated web build."""
from playwright.sync_api import expect
from isolated_web import BASE, DEMO, button, login, run

LEAVE = "/api/users/me/withdrawal"
PROFILE = "/api/users/102/profile"
OLD = "예전닉네임"


def settings(page, handlers):
    sent = []

    def confirm(route):
        sent.append(route.request.post_data_json)
        route.fulfill(status=204)

    handlers["GET", LEAVE] = lambda r: r.fulfill(json={
        "blockers": [], "pointBalance": 75, "matchingCount": 1, "pendingApplicationCount": 2, "confirmationToken": "synthetic",
    })
    handlers["POST", LEAVE] = confirm
    login(page, "/settings")
    page.locator('main a[href="/settings/withdraw"]').click()
    expect(page.locator("main")).to_contain_text("75 P")
    expect(page.locator("main")).to_contain_text("1건은 자동 취소")
    submit = button(page, "회원 탈퇴")
    submit.click()
    assert not sent
    page.locator('input[name="consent"]').check()
    page.once("dialog", lambda d: d.dismiss())
    submit.click()
    assert not sent
    page.once("dialog", lambda d: d.accept())
    submit.click()
    expect(page).to_have_url(BASE + "/login")
    assert sent == [{"consent": True, "confirmationToken": "synthetic"}]
    assert not page.evaluate("sessionStorage.getItem('haazy.web.session.v1')")


def changed(page, handlers):
    sent = []

    def confirm(route):
        sent.append(route.request.post_data_json)
        route.fulfill(status=409, json={"code": "WITHDRAWAL_CONFIRMATION_CHANGED"})

    handlers["GET", LEAVE] = lambda r: r.fulfill(json={
        "blockers": [], "pointBalance": 50 if sent else 75,
        "confirmationToken": "updated" if sent else "first",
    })
    handlers["POST", LEAVE] = confirm
    login(page, "/settings/withdraw")
    consent = page.locator('input[name="consent"]')
    consent.check()
    page.once("dialog", lambda d: d.accept())
    button(page, "회원 탈퇴").click()
    expect(page.locator("main")).to_contain_text("50 P")
    expect(consent).not_to_be_checked()
    assert sent == [{"consent": True, "confirmationToken": "first"}]


def blocked(page, handlers):
    handlers["GET", LEAVE] = lambda r: r.fulfill(json={
        "blockers": ["ERRAND_UNFINISHED", "POINT_HOLD_OR_SETTLEMENT_PENDING"],
        "pointBalance": 75, "confirmationToken": None,
    })
    login(page, "/settings/withdraw")
    expect(page.locator("main")).to_contain_text("운영자 검토")
    expect(page.locator("main")).to_contain_text("정산")
    expect(button(page, "회원 탈퇴")).to_have_count(0)


def retained(page, handlers):
    reads = []
    page.on("request", lambda r: reads.append(r.url) if "/profile?" in r.url else None)
    for index, (board, api, kind) in enumerate([
        ("community", "/community/posts", None), ("errands", "/api/errands", None),
        ("lost", "/lost/items", "LOST"), ("lost", "/lost/items", "FOUND"),
    ]):
        item = {**DEMO[api + "/1"]["json"], "authorWithdrawn": True,
                "authorNickname": OLD, "authorAvatarId": "star", "authorId": 102,
                "requesterId": 102, "requesterNickname": OLD, "requesterAvatarId": "heart",
                "author": {"nickname": OLD, "avatarId": "star"}}
        if kind:
            item["type"] = kind
        data = {"content": [item], "number": 0, "totalPages": 1} if board == "errands" else [item]
        handlers["GET", api] = lambda r: r.fulfill(json=data)
        handlers["GET", api + "/1"] = lambda r: r.fulfill(json=item)
        if index:
            page.goto(BASE + "/" + board)
        else:
            login(page, "/" + board)
        card = page.locator(f'main a[href="/{board}/1"]')
        expect(card.locator(".withdrawn-author")).to_have_text("탈퇴한 회원")
        expect(card).not_to_contain_text(OLD)
        card.click()
        byline = page.locator(".post-author")
        expect(byline).to_have_text("탈퇴한 회원")
        expect(byline.locator(".avatar")).to_have_css("background-color", "rgb(230, 230, 230)")
        expect(byline.locator(".avatar svg")).to_be_visible()
        expect(page.locator("a.post-author")).to_have_count(0)
        expect(page.locator("article")).not_to_contain_text(OLD)
        expect(page.locator("article .prose")).to_be_visible()
    assert not reads


def stale_list(page, handlers):
    api = "/community/posts"
    item = {**DEMO[api + "/1"]["json"], "authorId": 102, "authorNickname": OLD}
    handlers["GET", api] = lambda r: r.fulfill(json=[item, {**item, "id": 2, "authorId": 103,
                                                          "authorNickname": "다른 회원"}])
    handlers["GET", api + "/1"] = lambda r: r.fulfill(json={**item, "authorWithdrawn": True})
    login(page, "/community")
    card = page.locator('main a[href="/community/1"]')
    expect(card).to_contain_text(OLD)
    card.click()
    expect(page.locator(".post-author")).to_have_text("탈퇴한 회원")
    page.locator("main a.back").click()
    expect(card).to_contain_text("탈퇴한 회원")
    expect(card).not_to_contain_text(OLD)
    expect(page.locator('main a[href="/community/2"]')).to_contain_text("다른 회원")


def revalidate(page, handlers):
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={
        "id": 102, "nickname": OLD, "avatarId": "heart",
        "recruitingErrands": {"content": [], "page": 0, "size": 20, "totalPages": 0,
                              "totalElements": 0, "hasNext": False},
    })
    login(page, "/errands/6")
    expect(page.locator(".post-author")).to_contain_text(OLD)
    handlers["GET", PROFILE] = lambda r: r.fulfill(status=404, json={"code": "USER_NOT_FOUND"})
    with page.expect_response(lambda r: PROFILE in r.url and r.status == 404):
        page.locator(".post-author").click()
    expect(page.locator("main")).not_to_contain_text(OLD)
    expect(page.locator(".profilecard")).to_have_count(0)


run(settings, changed, blocked, retained, stale_list, revalidate)
