"""Only synthetic administrator and member fixtures are used."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, field, login, run

USERS = "/auth/admin/users"
FIRST = USERS + "/logic1%40example.invalid"
SECOND = USERS + "/logic2%40example.invalid"
BIG = 9007199254740993


def people():
    return [{"id": i, "email": f"logic{i}@example.invalid", "name": f"회원 {i}",
             "nickname": f"합성 회원 {i}", "grade": "BRONZE"} for i in [1, 2]]


def start(page, handlers, records):
    handlers["GET", USERS] = lambda r: r.fulfill(json=records)
    handlers["GET", FIRST] = lambda r: r.fulfill(json=records[0])
    handlers["GET", SECOND] = lambda r: r.fulfill(json=records[1])
    login(page, "/admin")
    page.get_by_role("link", name="회원 · 포인트 관리").click()
    field(page, "이메일 검색어").fill("logic")
    button(page, "회원 검색").press("Enter")
    choices = button(page, "회원 선택")
    expect(choices).to_have_count(2)
    return choices, page.locator("main .inset input[name=name]")


def changed_member(page, handlers):
    records = people()
    choices, name = start(page, handlers, records)
    # The address is unchanged but the search row and detail refer to different IDs.
    handlers["GET", FIRST] = lambda r: r.fulfill(json={**records[0], "id": 11})
    choices.first.click()
    expect(page.locator("main [role=alert]")).to_be_visible()
    expect(name).to_have_count(0)
    handlers["GET", FIRST] = lambda r: r.fulfill(json=records[0])
    choices.first.click()
    expect(name).to_have_value("회원 1")
    handlers["PATCH", FIRST] = lambda r: r.fulfill(json={**records[0], "id": 11, "name": "다른 기록"})
    name.fill("작성한 이름")
    button(page, "저장").click()
    expect(page.locator("main [role=alert]")).to_be_visible()
    expect(page.locator("main")).not_to_contain_text("회원 ID 11")
    expect(page.locator("main")).not_to_contain_text("다른 기록")
    expect(page.get_by_text("회원 정보를 저장했어요.")).to_have_count(0)
    expect(name).to_have_value("작성한 이름")
    expect(button(page, "저장")).to_be_disabled()
    expect(button(page, "포인트 충전")).to_be_disabled()
    expect(button(page, "회원 삭제")).to_be_disabled()
    choices.first.click()
    expect(name).to_have_value("회원 1")
    expect(button(page, "저장")).to_be_enabled()


def large_member(page, handlers):
    records = people()
    records[0]["id"] = BIG
    choices, name = start(page, handlers, records)
    choices.first.click()
    expect(name).to_have_value("회원 1")
    expect(page.locator("main .inset")).to_contain_text(f"회원 ID {BIG}")
    handlers["PATCH", FIRST] = lambda r: r.fulfill(json={**records[0], **r.request.post_data_json})
    name.fill("수정 완료")
    button(page, "저장").click()
    expect(page.locator("button.toast")).to_contain_text("회원 정보를 저장했어요.")
    expect(page.locator("main .inset")).to_contain_text(f"회원 ID {BIG}")
    expect(choices.first).to_have_attribute("aria-current", "true")


def reselect_during_write(page, handlers):
    records, held = people(), []
    choices, name = start(page, handlers, records)
    handlers["PATCH", FIRST] = held.append
    choices.first.click()
    name.fill("첫 회원 새 이름")
    with page.expect_request(lambda r: r.url == BASE + FIRST and r.method == "PATCH"):
        button(page, "저장").click()
    expect(choices.first).to_be_disabled()
    expect(choices.last).to_be_enabled()
    button(page, "회원 검색").click()
    expect(choices).to_have_count(2)
    expect(choices.first).to_be_disabled()
    choices.last.click()
    expect(name).to_have_value("회원 2")
    held.pop().fulfill(json={**records[0], "name": "첫 회원 새 이름"})
    expect(choices.first).to_be_enabled()
    expect(page.get_by_text("첫 회원 새 이름", exact=True)).to_be_visible()
    expect(name).to_have_value("회원 2")
    expect(choices.last).to_have_attribute("aria-current", "true")


def own_account(page, handlers):
    records = people()
    records[0].update(id=BIG, grade="ADMIN")
    # Adjacent 64-bit identifiers must stay distinct when the selection changes.
    records[1]["id"] = BIG - 1
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={
        **DEMO[PROFILE]["json"], "grade": "ADMIN", "id": str(BIG),
    })
    choices, name = start(page, handlers, records)
    remove = button(page, "회원 삭제")
    reason = "회원 관리에서는 본인 계정을 삭제할 수 없어요."
    choices.first.press("Enter")
    expect(name).to_have_value("회원 1")
    expect(remove).to_be_disabled()
    expect(remove).to_have_accessible_description(reason)
    expect(button(page, "저장")).to_be_enabled()
    choices.last.press("Enter")
    expect(name).to_have_value("회원 2")
    expect(remove).to_be_enabled()
    expect(page.get_by_text(reason, exact=True)).to_have_count(0)
    choices.first.press("Enter")
    expect(remove).to_be_disabled()
    expect(page.get_by_text(reason, exact=True)).to_be_visible()


def own_email(page, handlers):
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={
        **DEMO[PROFILE]["json"], "grade": "ADMIN", "id": 72, "email": "Logic2@example.invalid",
    })
    choices, name = start(page, handlers, people())
    choices.last.click()
    expect(name).to_have_value("회원 2")
    expect(button(page, "회원 삭제")).to_be_disabled()
    expect(page.locator("#self-delete-reason")).to_be_visible()


run(changed_member, large_member, reselect_during_write, own_account, own_email, admin=True)
