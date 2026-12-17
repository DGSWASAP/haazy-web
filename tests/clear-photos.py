"""Only clear photos picked in this editor. All photos and APIs are local fixtures."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

PHOTO = next((ROOT / "demo/media").glob("*.jpg"))
DRAFT = "/api/ai/post-drafts"


def pick(page, n):
    picker = page.locator('input[type="file"]')
    picker.set_input_files([PHOTO] * n)
    expect(page.locator(".previews img")).to_have_count(n)
    return picker


def clear(page, n):
    return button(page, f"새 사진 {n}장 모두 빼기")


def new_post(page, handlers):
    login(page, "/write")
    page.get_by_role("link", name="커뮤니티 글").press("Enter")
    field(page, "제목").fill("내 제목")
    body = page.get_by_role("textbox", name="내용", exact=True)
    body.fill("내용 그대로")
    picker = pick(page, 5)
    expect(picker).to_have_accessible_description("5 / 5장")
    picker.set_input_files(PHOTO)
    expect(page.get_by_role("alert")).to_contain_text("최대 5장")
    clear(page, 5).press("Enter")
    expect(picker).to_be_focused()
    expect(picker).to_have_accessible_description("0 / 5장")
    expect(page.locator(".previews img")).to_have_count(0)
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(clear(page, 5)).to_have_count(0)
    expect(field(page, "제목")).to_have_value("내 제목")
    expect(body).to_have_value("내용 그대로")
    pick(page, 2)
    button(page, "1번 삭제").press("Enter")
    expect(picker).to_have_accessible_description("1 / 5장")
    expect(clear(page, 2)).to_have_count(0)
    expect(button(page, "1번 삭제")).to_be_enabled()


def edit(path, link):
    def scenario(page, handlers):
        url = path + "/photos/1"
        item = {**DEMO[path]["json"], "photos": [{"id": 1, "url": url}]}
        handlers["GET", path] = lambda r: r.fulfill(json=item)
        handlers["GET", url] = lambda r: r.fulfill(path=PHOTO, content_type="image/jpeg")
        login(page, link)
        field(page, "장소").fill("편집 중인 위치")
        existing = page.locator(".gallery img")
        expect(existing).to_be_visible()
        before = existing.get_attribute("src")
        picker = pick(page, 3)
        expect(picker).to_have_accessible_description("4 / 5장")
        clear(page, 3).click()
        expect(picker).to_be_focused()
        expect(picker).to_have_accessible_description("1 / 5장")
        expect(page.locator(".previews img")).to_have_count(0)
        expect(existing).to_have_attribute("src", before)
        expect(button(page, "등록한 1번 사진 삭제")).to_be_enabled()
        expect(field(page, "장소")).to_have_value("편집 중인 위치")
        pick(page, 4)
        expect(picker).to_have_accessible_description("5 / 5장")

    scenario.__name__ = "clear_new_in_" + link.split("/")[1]
    return scenario


def late_draft(page, handlers):
    pending = []
    handlers["POST", DRAFT] = pending.append
    login(page, "/community/new")
    picker = pick(page, 2)
    page.get_by_text("사진으로 AI 초안 작성", exact=True).click()
    choose_photo = page.get_by_role("combobox", name="AI에 보낼 사진").is_visible()
    with page.expect_request(BASE + DRAFT + "*"):
        start = "1번 사진" if choose_photo else "첫 사진"
        button(page, start + "으로 초안 만들기").press("Enter")
        if choose_photo:
            button(page, "동의하고 생성").press("Enter")
    with page.expect_event("requestfailed", predicate=lambda r: r.url.startswith(BASE + DRAFT)):
        clear(page, 2).press("Enter")
    pending.pop().abort()
    expect(picker).to_be_focused()
    expect(page.locator(".previews img")).to_have_count(0)
    expect(page.get_by_text("사진으로 AI 초안 작성", exact=True)).to_have_count(0)
    expect(field(page, "제목")).to_have_value("")
    expect(page.get_by_role("dialog")).to_have_count(0)


def saving(page, handlers):
    pending = []
    handlers["POST", "/api/errands"] = pending.append
    login(page, "/errands/new")
    field(page, "제목").fill("심부름")
    page.get_by_role("textbox", name="내용", exact=True).fill("작성 중")
    field(page, "장소").fill("도서관")
    field(page, "보상 포인트").fill("500")
    pick(page, 2)
    with page.expect_request(BASE + "/api/errands"):
        button(page, "게시글 등록").press("Enter")
    expect(clear(page, 2)).to_be_disabled()
    pending.pop().fulfill(status=400, json={"message": "입력 확인"})
    expect(clear(page, 2)).to_be_enabled()
    expect(page.locator(".previews img")).to_have_count(2)


run(new_post, edit("/lost/items/3", "/lost/3/edit"), edit("/api/errands/5", "/errands/5/edit"), late_draft, saving)
