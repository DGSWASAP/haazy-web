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
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=result)
    with page.expect_request(BASE + PROFILE):
        retry.click()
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


run(refresh_while_writing, rejected_refresh, different_profile)
