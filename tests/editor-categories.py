"""Preserve the saved category when editing other fields."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run


def edit(page, handlers, *, errand):
    path = "/api/errands/5" if errand else "/lost/items/3"
    link = "/errands/5" if errand else "/lost/3"
    category = 0 if errand else 17
    record = {**DEMO[path]["json"], "categoryId": category}
    handlers["GET", path] = lambda r: r.fulfill(json=record)
    handlers["PATCH", path] = lambda r: r.fulfill(json=record)
    login(page, link)
    page.get_by_role("link", name="수정", exact=True).click()
    field(page, "제목").fill("제목만 바꾸기")
    with page.expect_request(lambda r: r.method == "PATCH" and r.url == BASE + path) as request:
        button(page, "수정 저장").click()
    assert request.value.post_data_json["categoryId"] == category
    expect(page).to_have_url(BASE + link)
    if not errand:
        page.get_by_role("link", name="수정", exact=True).click()
        page.get_by_role("combobox", name="카테고리").select_option("5")
        with page.expect_request(lambda r: r.method == "PATCH") as changed:
            button(page, "수정 저장").click()
        assert changed.value.post_data_json["categoryId"] == 5


def zero(page, handlers):
    edit(page, handlers, errand=True)


def archived(page, handlers):
    edit(page, handlers, errand=False)


def empty(page, handlers):
    path = "/lost/items/categories"
    handlers["GET", path] = lambda r: r.fulfill(json=[])
    login(page, "/lost/new")
    expect(page.get_by_role("alert")).to_contain_text("분류")
    del handlers["GET", path]
    button(page, "다시 시도").click()
    expect(page.get_by_role("combobox", name="카테고리")).to_have_value("5")
    expect(button(page, "게시글 등록")).to_be_enabled()


run(zero, archived, empty)
