"""Choose an attached photo, consent and review without contacting an AI service."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, ROOT, button, field, login, run

PATH = "/api/ai/post-drafts"
PHOTO = next((ROOT / "demo/media").glob("*.jpg")).read_bytes()
IMAGES = [{"name": name, "mimeType": "image/jpeg", "buffer": PHOTO} for name in ("first.jpg", "second.jpg")]
RESULT = {"title": "제안 제목", "content": "제안 본문\n두 번째 줄"}


def editor(page, kind, files):
    login(page, "/write")
    name = {"ERRAND": "심부름 요청", "COMMUNITY": "커뮤니티 글"}.get(kind, "분실·습득물 등록")
    page.get_by_role("link", name=name).press("Enter")
    field(page, "제목").fill("내 제목")
    body = page.get_by_role("textbox", name="내용", exact=True)
    body.fill("내 본문")
    if kind != "COMMUNITY":
        field(page, "장소").fill("도서관")
    if kind == "ERRAND":
        field(page, "보상 포인트").fill("50")
    if kind in ("LOST", "FOUND"):
        page.get_by_role("combobox", name="유형", exact=True).select_option(kind)
        field(page, "날짜").fill("2026-12-11")
    page.locator("input[type=file]").set_input_files(files)
    expect(page.locator(".previews img")).to_have_count(len(files))
    page.get_by_text("사진으로 AI 초안 작성", exact=True).click()
    field(page, "추가 설명").fill("학교 행사")
    return body


def review(kind):
    def scenario(page, handlers):
        requests = []

        def generate(route):
            query = parse_qs(urlsplit(route.request.url).query)
            data = route.request.post_data_buffer
            requests.append((query, data.count(b'filename="second.jpg"'), data.count(b'filename="first.jpg"')))
            route.fulfill(json=RESULT)

        handlers["POST", PATH] = generate
        body = editor(page, kind, IMAGES)
        category = page.get_by_role("combobox", name="카테고리")
        if kind == "COMMUNITY":
            expect(category).to_have_count(0)
        else:
            original_category = category.input_value()
        page.get_by_role("combobox", name="AI에 보낼 사진").select_option(index=1)
        start = button(page, "2번 사진으로 초안 만들기")
        start.press("Enter")
        consent = page.get_by_role("dialog", name="외부 AI 전송")
        expect(consent).to_contain_text("2번 사진")
        expect(consent).to_contain_text("second.jpg")
        expect(consent).to_contain_text("학교 행사")
        page.keyboard.press("Escape")
        expect(start).to_be_focused()
        assert not requests

        for action in ["취소", "초안 적용"]:
            start.click()
            button(page, "동의하고 생성").press("Enter")
            preview = page.get_by_role("dialog", name="AI 초안 검토")
            expect(preview).to_contain_text(RESULT["title"])
            expect(preview).to_contain_text(RESULT["content"])
            expect(field(page, "제목")).to_have_value("내 제목")
            expect(body).to_have_value("내 본문")
            button(page, action).press("Enter")
            expect(preview).to_have_count(0)
            expect(start).to_be_focused()
            if action == "취소":
                expect(field(page, "제목")).to_have_value("내 제목")
                expect(body).to_have_value("내 본문")

        assert requests == [({"postType": [kind], "context": ["학교 행사"]}, 1, 0)] * 2, requests
        expect(field(page, "제목")).to_have_value(RESULT["title"])
        expect(body).to_have_value(RESULT["content"])
        if kind == "COMMUNITY":
            expect(category).to_have_count(0)
        else:
            expect(category).to_have_value(original_category)
        expect(page.locator(".previews img")).to_have_count(2)
        if kind != "COMMUNITY":
            expect(field(page, "장소")).to_have_value("도서관")
        if kind == "ERRAND":
            expect(field(page, "보상 포인트")).to_have_value("50")
        if kind in ("LOST", "FOUND"):
            expect(page.get_by_role("combobox", name="유형", exact=True)).to_have_value(kind)
            expect(field(page, "날짜")).to_have_value("2026-12-11")

    scenario.__name__ = "review_" + kind.lower()
    return scenario


def cancel_while_waiting(page, handlers):
    pending = []
    handlers["POST", PATH] = pending.append
    body = editor(page, "LOST", IMAGES[:1])
    start = button(page, "첫 사진으로 초안 만들기")
    for change in ("cancel", "edit", "type", "collapse"):
        start.press("Enter")
        with page.expect_request(BASE + PATH + "*"):
            button(page, "동의하고 생성").click()
        with page.expect_event("requestfailed", predicate=lambda req: req.url.startswith(BASE + PATH)):
            if change == "cancel":
                button(page, "초안 생성 취소").press("Enter")
            elif change == "edit":
                body.fill("새 본문")
            elif change == "type":
                page.get_by_role("combobox", name="유형", exact=True).select_option("FOUND")
            else:
                page.get_by_text("사진으로 AI 초안 작성", exact=True).click()
        pending.pop().abort()
        if change == "collapse":
            page.get_by_text("사진으로 AI 초안 작성", exact=True).click()
        expect(start).to_be_enabled()
        expect(page.get_by_role("dialog")).to_have_count(0)
        expect(field(page, "제목")).to_have_value("내 제목")
        expect(body).to_have_value("내 본문" if change == "cancel" else "새 본문")
    assert not pending


def long_result(page, handlers):
    handlers["POST", PATH] = lambda route: route.fulfill(json={"title": "긴" * 100, "content": "a" * 2000})
    editor(page, "ERRAND", IMAGES[:1])
    if page.viewport_size["width"] == 390:
        page.set_viewport_size({"width": 640, "height": 360})
    button(page, "첫 사진으로 초안 만들기").press("Enter")
    button(page, "동의하고 생성").press("Enter")
    preview = page.get_by_role("dialog", name="AI 초안 검토")
    expect(preview).to_be_visible()
    expect(button(page, "초안 적용")).to_be_in_viewport()
    expect(button(page, "취소")).to_be_in_viewport()
    assert preview.evaluate("el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight")
    page.keyboard.press("Escape")
    expect(field(page, "제목")).to_have_value("내 제목")


def removed_photo_and_bad_response(page, handlers):
    sent = []

    def generate(route):
        body = route.request.post_data_buffer
        sent.append((b'filename="second.jpg"' in body, b'filename="first.jpg"' in body))
        route.fulfill(json={"title": "누락된 본문"})

    handlers["POST", PATH] = generate
    body = editor(page, "COMMUNITY", IMAGES)
    page.get_by_role("combobox", name="AI에 보낼 사진").select_option(index=1)
    button(page, "1번 삭제").click()
    button(page, "첫 사진으로 초안 만들기").click()
    expect(page.get_by_role("dialog")).to_contain_text("second.jpg")
    button(page, "동의하고 생성").click()
    expect(page.get_by_text("AI 초안 응답이 올바르지 않습니다.", exact=False)).to_be_visible()
    assert sent == [(True, False)]
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(field(page, "제목")).to_have_value("내 제목")
    expect(body).to_have_value("내 본문")


def leave_while_waiting(page, handlers):
    pending = []
    handlers["POST", PATH] = pending.append
    editor(page, "COMMUNITY", IMAGES[:1])
    button(page, "첫 사진으로 초안 만들기").click()
    with page.expect_request(BASE + PATH + "*"):
        button(page, "동의하고 생성").click()
    with page.expect_event("requestfailed", predicate=lambda req: req.url.startswith(BASE + PATH)):
        page.go_back()
    pending.pop().abort()
    expect(page.get_by_role("link", name="커뮤니티 글")).to_be_visible()
    expect(page.get_by_role("dialog")).to_have_count(0)


def expire_while_reviewing(page, handlers):
    handlers["POST", PATH] = lambda route: route.fulfill(json=RESULT)
    editor(page, "COMMUNITY", IMAGES[:1])
    button(page, "첫 사진으로 초안 만들기").click()
    button(page, "동의하고 생성").click()
    expect(page.get_by_role("dialog", name="AI 초안 검토")).to_be_visible()
    page.evaluate("sessionStorage.clear()")
    button(page, "초안 적용").press("Enter")
    expect(field(page, "학교 이메일")).to_be_visible()
    expect(page.get_by_role("dialog")).to_have_count(0)


run(review("ERRAND"), review("LOST"), review("FOUND"), review("COMMUNITY"),
    cancel_while_waiting, long_result, removed_photo_and_bad_response,
    leave_while_waiting, expire_while_reviewing)
