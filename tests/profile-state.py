"""A profile refresh must not clear a different page's in-progress form."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, field, login, run


def member(**fields):
    return {**DEMO[PROFILE]["json"], "grade": "BRONZE", **fields}


def start_edit(page, handlers):
    saves = []
    handlers["PATCH", PROFILE] = saves.append
    login(page, "/me")
    page.get_by_role("link", name="프로필 수정").click()
    field(page, "닉네임").fill("변경한 별명")
    with page.expect_request(lambda r: r.method == "PATCH" and r.url == BASE + PROFILE):
        button(page, "저장").click()
    # The request event can precede delivery to the mock route handler.
    expect(button(page, "처리 중…")).to_be_disabled()
    assert len(saves) == 1
    return saves


def refresh_while_writing(page, handlers):
    saves = start_edit(page, handlers)
    menu = ".dock" if page.viewport_size["width"] < 901 else ".sidebar"
    page.locator(menu + ' a[href="/write"]').click()
    page.get_by_role("link", name="커뮤니티 글").click()
    field(page, "제목").fill("작성 중인 글")
    handlers["GET", PROFILE] = lambda r: r.fulfill(status=503, json={})
    result = member(nickname="변경한 별명")
    with page.expect_request(BASE + PROFILE):
        saves.pop().fulfill(json=result)
    retry = button(page, "다시 시도")
    expect(retry).to_be_visible()
    expect(field(page, "제목")).to_have_value("작성 중인 글")
    expect(page.locator(".accountlink")).to_have_attribute("aria-label", "변경한 별명 마이페이지")
    reads = []
    handlers["GET", PROFILE] = reads.append
    with page.expect_request(BASE + PROFILE):
        retry.click()
    expect(retry).to_be_disabled()
    expect(field(page, "제목")).to_have_value("작성 중인 글")
    assert len(reads) == 1
    reads.pop().fulfill(status=503, json={})
    expect(retry).to_be_enabled()
    with page.expect_request(BASE + PROFILE):
        retry.press("Enter")
    expect(retry).to_be_disabled()
    reads.pop().fulfill(json=result)
    expect(retry).to_have_count(0)
    expect(field(page, "제목")).to_have_value("작성 중인 글")
    expect(page).to_have_url(BASE + "/community/new")


def rejected_refresh(page, handlers):
    saves = start_edit(page, handlers)
    handlers["GET", PROFILE] = lambda r: r.fulfill(status=403, json={})
    saves.pop().fulfill(json=member(nickname="변경한 별명"))
    expect(page.get_by_role("alert")).to_contain_text("회원 정보")
    expect(page.locator(".shell")).to_have_count(0)
    expect(button(page, "로그아웃")).to_be_enabled()


def different_profile(page, handlers):
    saves = start_edit(page, handlers)
    other = member(id=DEMO[PROFILE]["json"]["id"] + 5, nickname="다른 합성 회원")
    saves.pop().fulfill(json=other)
    expect(page.get_by_role("alert")).to_contain_text("저장 결과")
    expect(page).to_have_url(BASE + "/me/edit")
    expect(field(page, "닉네임")).to_have_value("변경한 별명")
    expect(page.locator(".accountlink")).not_to_have_attribute("aria-label", "다른 합성 회원 마이페이지")


def different_refresh(page, handlers):
    saves = start_edit(page, handlers)
    saved = member(nickname="변경한 별명")
    other = member(id=saved["id"] + 5, nickname="다른 합성 회원")
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=other)
    saves.pop().fulfill(json=saved)
    expect(page.get_by_role("alert")).to_contain_text("회원 정보")
    expect(page.locator(".shell")).to_have_count(0)
    expect(button(page, "로그아웃")).to_be_enabled()
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=saved)
    button(page, "다시 시도").click()
    expect(page.get_by_role("heading", name=saved["nickname"])).to_be_visible()


def large_profile(page, handlers):
    number = 9007199254740993
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=member(id=number))
    saves = start_edit(page, handlers)
    refreshed = member(id=number, nickname="변경한 별명")
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=refreshed)
    with page.expect_response(lambda r: r.url == BASE + PROFILE and r.request.method == "GET"):
        saves.pop().fulfill(json={**refreshed, "id": str(number)})
    expect(page.get_by_role("heading", name=refreshed["nickname"])).to_be_visible()
    handlers["GET", "/community/posts"] = lambda r: r.fulfill(json=[
        dict(id=i, title=f"글 {i}", content="본문", authorId=author)
        for i, author in enumerate((number - 1, number), 1)
    ])
    page.get_by_role("link", name="내 게시글").click()
    expect(page.locator(".postrow h3")).to_have_text(["글 2"])


def reopen_edit(page, handlers):
    original = member(name="처음 이름", nickname="처음 별명", avatarId="default", introduction="처음 소개")
    saved = member(name="새 이름", nickname="새 별명", avatarId="heart", introduction="새 소개")
    saves = []
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=original)
    handlers["PATCH", PROFILE] = saves.append
    login(page, "/me")
    edit = page.get_by_role("link", name="프로필 수정")
    edit.click()
    icon = page.get_by_role("combobox", name="프로필 아이콘")
    intro = page.get_by_role("textbox", name="자기소개", exact=True)
    field(page, "이름").fill(saved["name"])
    field(page, "닉네임").fill(saved["nickname"])
    intro.fill(saved["introduction"])
    icon.select_option(saved["avatarId"])
    with page.expect_request(lambda r: r.method == "PATCH"):
        button(page, "저장").click()
    page.locator("main a.back").click()
    edit.click()
    field(page, "닉네임").fill("다음 별명")
    button(page, "저장").click()
    expect(page.get_by_role("alert")).to_contain_text("저장 중")
    assert len(saves) == 1
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=saved)
    with page.expect_response(lambda r: r.url == BASE + PROFILE and r.request.method == "GET"):
        saves.pop().fulfill(json=saved)
    expect(field(page, "닉네임")).to_have_value("다음 별명")
    expect(field(page, "이름")).to_have_value(saved["name"])
    expect(intro).to_have_value(saved["introduction"])
    expect(icon).to_have_value("heart")
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={**saved, "nickname": "다음 별명"})
    with page.expect_request(lambda r: r.method == "PATCH") as last:
        button(page, "저장").click()
    assert last.value.post_data_json == {"nickname": "다음 별명"}
    saves.pop().fulfill(json={**saved, "nickname": "다음 별명"})
    expect(page).to_have_url(BASE + "/me")
    expect(page.get_by_role("heading", name="다음 별명")).to_be_visible()


def clear_introduction(page, handlers):
    original = member(introduction="기존 소개")
    writes = []

    def save(route):
        writes.append(route.request.post_data_json)
        if len(writes) == 1:
            return route.fulfill(status=503, json={})
        original.update(writes[-1])
        route.fulfill(json=original)

    handlers["GET", PROFILE] = lambda r: r.fulfill(json=original)
    handlers["PATCH", PROFILE] = save
    login(page, "/me/edit")
    intro = page.get_by_role("textbox", name="자기소개", exact=True)
    intro.fill("")
    button(page, "저장").click()
    expect(page.get_by_role("alert")).to_be_visible()
    expect(intro).to_have_value("")
    button(page, "저장").click()
    expect(page).to_have_url(BASE + "/me")
    assert writes == [{"introduction": ""}] * 2


def restore_nickname(page, handlers, reply, *, applied=True):
    saved = member(nickname="처음 별명")
    writes = []

    def patch(route):
        writes.append(route.request.post_data_json)
        if applied or len(writes) > 1:
            saved.update(writes[-1])
        if len(writes) == 1:
            return route.fulfill(**reply)
        route.fulfill(json=saved)

    handlers["GET", PROFILE] = lambda r: r.fulfill(json=saved)
    handlers["PATCH", PROFILE] = patch
    login(page, "/me")
    page.get_by_role("link", name="프로필 수정").click()
    nickname = field(page, "닉네임")
    nickname.fill("변경한 별명")
    button(page, "저장").click()
    expect(page.get_by_role("alert")).to_be_visible()
    if not applied:
        expect(page.get_by_role("alert")).to_have_text(reply["json"]["message"])
    expect(nickname).to_have_value("변경한 별명")
    assert writes == [{"nickname": "변경한 별명"}]

    nickname.fill("처음 별명")
    button(page, "저장").click()
    expect(page).to_have_url(BASE + "/me")
    assert writes[1:] == ([{"nickname": "처음 별명"}] if applied else [])
    assert saved["nickname"] == "처음 별명"


def empty_reply(page, handlers):
    restore_nickname(page, handlers, {"status": 204})


def malformed_reply(page, handlers):
    restore_nickname(page, handlers, {"status": 200, "body": "{", "content_type": "application/json"})


def invalid_profile(page, handlers):
    restore_nickname(page, handlers, {"status": 200, "json": {"nickname": "변경한 별명"}})


def wrong_member(page, handlers):
    other = member(id=DEMO[PROFILE]["json"]["id"] + 5, nickname="변경한 별명")
    restore_nickname(page, handlers, {"status": 200, "json": other})


def rejected_patch(page, handlers):
    reply = {"status": 409, "json": {"message": "이미 사용 중인 별명입니다."}}
    restore_nickname(page, handlers, reply, applied=False)


run(refresh_while_writing, rejected_refresh, different_profile, different_refresh, large_profile,
    reopen_edit, clear_introduction, empty_reply, malformed_reply, invalid_profile, wrong_member, rejected_patch)
