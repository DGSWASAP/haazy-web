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
    page.locator("input[type=file]").set_input_files(PHOTO)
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
    button(page, "1번 삭제").click()
    pending.pop().fulfill(json={"title": "제안", "content": "초안"})
    expect(page.locator(".previews img")).to_have_count(0)
    expect(field(page, "제목")).to_have_value("")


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


run(protect_draft, attachments, existing_time)
