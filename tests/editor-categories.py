"""Use the community default on create while preserving other category controls."""
import json
from email.parser import BytesParser
from email.policy import default

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run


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


POSTS = "/community/posts"
DETAIL = POSTS + "/6"
TEXT = {"title": "합성 제목", "content": "합성 내용"}


def create(page, handlers, *, photo):
    reads, writes = [], []
    path = POSTS + ("/with-photos" if photo else "")
    record = {**DEMO[DETAIL]["json"], **TEXT, "categoryId": 4,
              "imageUrls": [DETAIL + "/photos/5"] if photo else []}

    if photo:
        record["categoryName"] = "카테고리4"

    def listing(route):
        reads.append(route.request.url)
        route.fulfill(status=503, json={})

    def save(route):
        writes.append(route.request)
        route.fulfill(status=201, json=record)

    handlers["GET", POSTS] = listing
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=record)
    handlers["POST", path] = save
    if photo:
        login(page, "/write")
        for label, value in [("심부름 요청", "1"), ("분실·습득물 등록", "5")]:
            page.get_by_role("link", name=label).click()
            category = page.get_by_role("combobox", name="카테고리")
            expect(category).to_have_value(value)
            if value == "5":
                category.select_option("6")
                page.get_by_role("combobox", name="유형").select_option("FOUND")
            page.go_back()
        page.get_by_role("link", name="커뮤니티 글").press("Enter")
        page.locator("input[type=file]").set_input_files(next((ROOT / "demo/media").glob("*.jpg")))
        expect(page.locator(".previews img")).to_have_count(1)
    else:
        login(page, "/community/new")
    title = field(page, "제목")
    body = page.get_by_role("textbox", name="내용", exact=True)
    submit = button(page, "게시글 등록")
    expect(title).to_be_editable()
    expect(page.locator('[name="categoryId"]')).to_have_count(0)
    expect(page.locator(".posteditor")).not_to_contain_text("카테고리")
    submit.click()
    expect(title).to_be_focused()
    title.fill(TEXT["title"])
    submit.click()
    expect(body).to_be_focused()
    body.fill("   ")
    submit.click()
    expect(page.locator(".posteditor [role=alert]")).to_contain_text("게시글 내용")
    assert not writes
    body.fill(TEXT["content"])
    submit.click()
    expect(page).to_have_url(BASE + "/community/6")
    expect(page.get_by_role("heading", name=TEXT["title"])).to_be_visible()
    expect(page.locator("article .prose")).to_have_text(TEXT["content"])
    assert not reads and len(writes) == 1
    request = writes[0]
    if photo:
        headers = ("Content-Type: " + request.headers["content-type"] + "\r\n\r\n").encode()
        message = BytesParser(policy=default).parsebytes(headers + request.post_data_buffer)
        post, image = list(message.iter_parts())
        assert post.get_param("name", header="content-disposition") == "post"
        assert image.get_param("name", header="content-disposition") == "photos"
        assert post.get_content_type() == "application/json"
        data = json.loads(post.get_payload(decode=True))
        expect(page.locator("article .photo-open")).to_have_count(1)
    else:
        data = request.post_data_json
    assert data == {**TEXT, "categoryId": 4}
    expect(page.locator("article .meta .tag")).to_have_count(0)
    expect(page.locator("article .meta")).not_to_contain_text("카테고리")
    handlers["GET", POSTS] = lambda r: r.fulfill(json=[record])
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/community")
    row = page.locator('.postrow[href="/community/6"]')
    expect(row.locator("h3")).to_have_text(TEXT["title"])
    expect(row.locator("small")).to_have_count(0)
    expect(row).not_to_contain_text("카테고리")
    page.goto(BASE + "/")
    expect(row.locator("h3")).to_have_text(TEXT["title"])
    expect(row.locator("small")).to_have_count(0)


def direct_post(page, handlers):
    create(page, handlers, photo=False)


def photo_post(page, handlers):
    create(page, handlers, photo=True)


def edit_post(page, handlers):
    record = {**DEMO[DETAIL]["json"], "categoryId": 17, "categoryName": "기존 분류"}
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=record)
    handlers["PATCH", DETAIL] = lambda r: r.fulfill(status=204)
    login(page, "/community/6/edit")
    category = page.get_by_role("combobox", name="카테고리")
    expect(category).to_have_value("17")
    expect(category).to_be_disabled()
    field(page, "제목").fill(TEXT["title"])
    with page.expect_request(lambda r: r.method == "PATCH" and r.url == BASE + DETAIL) as patch:
        button(page, "수정 저장").click()
    assert patch.value.post_data_json == {"title": TEXT["title"], "content": record["content"]}
    expect(page.locator("article .tag")).to_have_text("기존 분류")


def existing_default(page, handlers):
    record = {**DEMO[DETAIL]["json"], "categoryId": "4", "category": {"name": " 카테고리  4 "}}
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=record)
    login(page, "/community/6")
    expect(page.locator("article .meta .post-author")).to_be_visible()
    expect(page.locator("article .meta .tag")).to_have_count(0)
    page.get_by_role("link", name="수정", exact=True).click()
    category = page.get_by_role("combobox", name="카테고리")
    expect(category).to_be_disabled()
    expect(category).to_have_value("4")
    expect(category.locator("option:checked")).to_have_text("기본 분류")


run(zero, archived, empty, direct_post, photo_post, edit_post, existing_default)
