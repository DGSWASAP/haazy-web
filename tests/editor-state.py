"""Run after npm run build:vercel. Hold responses to verify the editor's submission boundary."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

PHOTO = next((ROOT / "demo/media").glob("*.jpg"))
LOST = "/lost/items"


def protect_draft(page, handlers):
    pending = []
    path = "/api/ai/post-drafts"
    handlers["POST", path] = pending.append
    login(page, "/community/new")
    pick = page.locator("input[type=file]")
    with page.expect_file_chooser() as chooser:
        pick.press("Enter")
    chooser.value.set_files(PHOTO)
    expect(pick).to_have_accessible_description("1 / 5장")
    expect(pick).to_be_focused()
    page.get_by_text("사진으로 AI 초안 작성", exact=True).click()
    generate = button(page, "첫 사진으로 초안 만들기")
    with page.expect_request(BASE + path + "*"):
        generate.click()
    field(page, "제목").fill("직접 입력")
    page.get_by_role("textbox", name="내용", exact=True).fill("수정한 본문")
    pending.pop().fulfill(json={"title": "이전 제안", "content": "이전 초안"})
    expect(generate).to_be_enabled()
    expect(field(page, "제목")).to_have_value("직접 입력")
    expect(page.get_by_role("textbox", name="내용", exact=True)).to_have_value("수정한 본문")
    field(page, "제목").fill("")
    page.get_by_role("textbox", name="내용", exact=True).fill("")
    with page.expect_request(BASE + path + "*"):
        generate.click()
    button(page, "1번 삭제").press("Enter")
    expect(pick).to_be_focused()
    expect(pick).to_have_accessible_description("0 / 5장")
    pending.pop().fulfill(json={"title": "제안", "content": "초안"})
    expect(page.locator(".previews img")).to_have_count(0)
    expect(field(page, "제목")).to_have_value("")


def retry_draft(page, handlers):
    pending = []
    path = "/api/ai/post-drafts"
    handlers["POST", path] = pending.append
    login(page, "/write")
    page.get_by_role("link", name="커뮤니티 글").click()
    with page.expect_file_chooser() as picker:
        page.locator(".upload").click()
    picker.value.set_files(PHOTO)
    page.get_by_text("사진으로 AI 초안 작성", exact=True).click()
    field(page, "추가 설명").fill("학교 소식")
    generate = button(page, "첫 사진으로 초안 만들기")
    progress = page.locator("main [role=status]")
    with page.expect_request(BASE + path + "*"):
        generate.press("Enter")
    expect(progress).to_contain_text("AI 초안을 만들고 있어요")
    expect(generate).to_be_disabled()
    pending.pop().fulfill(status=503, json={"code": "AI_UNAVAILABLE", "message": "서버의 API 설정을 확인해주세요."})
    expect(page.get_by_role("alert")).to_contain_text("잠시 후 다시 시도해주세요")
    expect(progress).to_have_count(0)
    expect(field(page, "추가 설명")).to_have_value("학교 소식")
    with page.expect_request(BASE + path + "*"):
        generate.click()
    pending.pop().fulfill(json={"title": "동아리", "content": "모집 안내"})
    expect(field(page, "제목")).to_have_value("동아리")
    expect(page.get_by_role("textbox", name="내용", exact=True)).to_have_value("모집 안내")
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(page.locator(".sr[role=status]")).to_contain_text("AI 초안")


def selection_limit(page, handlers):
    login(page, "/write")
    page.get_by_role("link", name="커뮤니티 글").press("Enter")
    picker = page.locator("input[type=file]")
    picker.set_input_files([PHOTO] * 5)
    expect(picker).to_have_accessible_description("5 / 5장")
    picker.set_input_files(PHOTO)
    warning = page.get_by_role("alert")
    expect(warning).to_contain_text("최대 5장")
    expect(warning).to_be_in_viewport()
    assert warning.bounding_box()["y"] < page.locator(".previews").bounding_box()["y"]
    expect(page.locator(".previews img")).to_have_count(5)
    button(page, "1번 삭제").press("Enter")
    expect(warning).to_have_count(0)
    expect(picker).to_be_focused()
    expect(picker).to_have_accessible_description("4 / 5장")
    picker.set_input_files(PHOTO)
    expect(picker).to_have_accessible_description("5 / 5장")
    expect(warning).to_have_count(0)


def attachments(page, handlers):
    pending, uploads = [], []
    handlers["POST", LOST] = pending.append

    def fail_photo(route):
        uploads.append(route.request.method)
        route.fulfill(status=503, json={})

    handlers["POST", LOST + "/3/photos"] = fail_photo
    login(page, "/lost/new")
    field(page, "제목").fill("합성 물건")
    page.get_by_role("textbox", name="내용", exact=True).fill("합성 내용")
    field(page, "장소").fill("교실")
    field(page, "날짜").fill("2026-12-12")
    pick = page.locator("input[type=file]")
    pick.set_input_files([PHOTO, PHOTO])
    button(page, "2번 삭제").click()
    expect(page.locator(".previews img")).to_have_count(1)
    with page.expect_request(BASE + LOST):
        button(page, "게시글 등록").click()
    expect(pick).to_be_disabled()
    expect(button(page, "1번 삭제")).to_be_disabled()
    assert not uploads
    pending.pop().fulfill(json=DEMO[LOST + "/3"]["json"])
    expect(button(page, "남은 사진 1장 다시 첨부")).to_be_enabled()
    assert len(uploads) == 1
    expect(button(page, "게시글 등록")).to_be_disabled()


def replace_after_delete(page, handlers):
    path = LOST + "/3"
    photos = [{"id": n, "url": f"{path}/photos/{n}"} for n in range(1, 6)]
    reads = []
    deletes = []

    def read(route):
        reads.append(1)
        if len(reads) > 1:
            return route.fulfill(status=503, json={})
        route.fulfill(json={**DEMO[path]["json"], "photos": photos})

    handlers["GET", path] = read
    for photo in photos:
        handlers["GET", photo["url"]] = lambda r: r.fulfill(path=PHOTO, content_type="image/jpeg")
    handlers["DELETE", photos[0]["url"]] = deletes.append
    login(page, "/lost/3/edit")
    field(page, "제목").fill("수정 중인 글")
    gallery = page.locator(".gallery img")
    expect(gallery).to_have_count(5)
    first = button(page, "등록한 1번 사진 삭제")
    prompts = []
    page.once("dialog", lambda dialog: (prompts.append(dialog.message), dialog.dismiss()))
    button(page, "등록한 2번 사진 삭제").press("Enter")
    assert "2번 사진" in prompts[0] and "저장과 별도" in prompts[0] and not deletes
    for status, count in [(503, 5), (204, 4)]:
        page.once("dialog", lambda dialog: dialog.accept())
        with page.expect_request(lambda r: r.method == "DELETE"):
            first.press("Enter")
        deletes.pop().fulfill(status=status)
        expect(page.locator("input[type=file]")).to_be_enabled()
        expect(gallery).to_have_count(count)
        expect(first if status == 503 else page.locator("input[type=file]")).to_be_focused()
        expect(page.locator(".photocount")).to_have_text(f"{count} / 5장")
        if status == 503:
            expect(page.locator(".gallery > div").first.get_by_role("alert")).to_be_in_viewport()
        else:
            expect(page.get_by_role("alert")).to_have_count(0)
    page.locator("input[type=file]").set_input_files(PHOTO)
    expect(page.locator(".previews img")).to_have_count(1)
    expect(page.locator(".photocount")).to_have_text("5 / 5장")
    expect(field(page, "제목")).to_have_value("수정 중인 글")
    expect(page.get_by_role("alert")).to_have_count(0)
    assert len(reads) == 1


def existing_time(page, handlers):
    path = LOST + "/3"
    value = "15:02:37.123"
    record = {**DEMO[path]["json"], "occurredTime": value}
    handlers["GET", path] = handlers["PATCH", path] = lambda r: r.fulfill(json=record)
    login(page, "/lost/3/edit")
    for change, expected in [(None, value), ("09:45", "09:45:00"), ("", None)]:
        if change is not None:
            page.goto(BASE + "/lost/3/edit")
            page.locator("[type=time]").fill(change)
        field(page, "제목").fill("바꾼 제목")
        with page.expect_request(lambda r: r.method == "PATCH") as submitted:
            button(page, "수정 저장").click()
        assert submitted.value.post_data_json.get("occurredTime") == expected
        expect(page).to_have_url(BASE + "/lost/3")


run(protect_draft, retry_draft, selection_limit, attachments, replace_after_delete, existing_time)
