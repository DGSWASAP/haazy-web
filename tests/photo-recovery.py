"""Recover the editor's photo count and retry only unconfirmed attachments."""
import re

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, ROOT, button, field, login, run

PHOTO = next((ROOT / "demo/media").glob("*.jpg"))


def recover(page, handlers, *, lost):
    path = "/lost/items/3" if lost else "/api/errands/5"
    link = "/lost/3/edit" if lost else "/errands/5/edit"
    rows = [{"id": i, "url": f"{path}/photos/{i}"} for i in range(1, 6)]
    deleted = rows[0]["url"]
    deletes, reads = [], []

    def read(route):
        reads.append(1)
        route.fulfill(json={**DEMO[path]["json"], "photos": rows})

    def remove(route):
        deletes.append(1)
        if len(deletes) == 1:
            rows.pop(0)
            return route.abort()
        route.fulfill(status=404, json={})

    handlers["GET", path] = read
    for photo in rows:
        handlers["GET", photo["url"]] = lambda r: r.fulfill(path=PHOTO, content_type="image/jpeg")
    handlers["DELETE", deleted] = remove
    page.on("dialog", lambda d: d.accept())
    login(page, link)
    field(page, "제목").fill("수정 중인 제목")
    field(page, "장소").fill("수정 중인 장소")
    images = page.locator(".gallery img")
    first = button(page, "등록한 1번 사진 삭제")
    expect(images).to_have_count(5)
    images.first.click()
    viewer = page.get_by_role("dialog")
    button(viewer, "사진 닫기").click()
    expect(viewer).to_have_count(0)
    expect(field(page, "제목")).to_have_value("수정 중인 제목")
    assert not deletes
    first.press("Enter")
    expect(page.locator(".editor [role=alert]")).to_be_visible()
    expect(images).to_have_count(5)
    first.press("Enter")
    expect(images).to_have_count(4)
    expect(page.locator(".editor [role=alert]")).to_have_count(0)
    page.locator('input[type="file"]').set_input_files(PHOTO)
    expect(page.locator(".previews img")).to_have_count(1)
    expect(field(page, "제목")).to_have_value("수정 중인 제목")
    expect(field(page, "장소")).to_have_value("수정 중인 장소")
    assert len(reads) == len(deletes) == 2


def lost_delete(page, handlers):
    recover(page, handlers, lost=True)


def errand_delete(page, handlers):
    recover(page, handlers, lost=False)


def still_present(page, handlers):
    path = "/lost/items/3"
    photo = {"id": 1, "url": path + "/photos/1"}
    item = {**DEMO[path]["json"], "photos": [photo]}
    handlers["GET", path] = lambda r: r.fulfill(json=item)
    handlers["GET", photo["url"]] = lambda r: r.fulfill(path=PHOTO, content_type="image/jpeg")
    handlers["DELETE", photo["url"]] = lambda r: r.fulfill(status=404, json={})
    page.on("dialog", lambda d: d.accept())
    login(page, "/lost/3/edit")
    field(page, "제목").fill("편집 내용 유지")
    first = button(page, "등록한 1번 사진 삭제")
    with page.expect_request(lambda r: r.method == "GET" and r.url.endswith(path)):
        first.click()
    expect(page.locator(".editor [role=alert]")).to_be_visible()
    expect(page.locator(".gallery img")).to_have_count(1)
    expect(field(page, "제목")).to_have_value("편집 내용 유지")
    handlers["DELETE", photo["url"]] = lambda r: r.fulfill(status=204)
    first.press("Enter")
    expect(page.locator(".gallery img")).to_have_count(0)
    expect(page.locator(".editor [role=alert]")).to_have_count(0)


def upload(page, handlers, *, mismatch):
    path = "/api/errands/5"
    saves, uploads = [], []

    def create(route):
        saves.append(route.request.post_data_json)
        route.fulfill(json={"id": 5})

    def attach(route):
        match = re.search(rb'name="requestId"\r\n\r\n([a-f0-9-]+)', route.request.post_data_buffer)
        uploads.append(match.group(1).decode())
        number = 9007199254740993 if not mismatch else min(2, len(uploads))
        receipt = {"id": number, "url": f"{path}/photos/{number}"}
        if mismatch:
            # The second response repeats the preceding attachment's request ID.
            receipt["requestId"] = uploads[0] if len(uploads) == 2 else uploads[-1]
        route.fulfill(json=receipt)

    handlers["POST", "/api/errands"] = create
    handlers["POST", path + "/photos"] = attach
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], "title": "심부름 사진"})
    login(page, "/write")
    page.get_by_role("link", name="심부름 요청").click()
    field(page, "제목").fill("심부름 사진")
    page.get_by_role("textbox", name="내용", exact=True).fill("합성 내용")
    page.locator("input[type=file]").set_input_files([PHOTO, PHOTO] if mismatch else [PHOTO])
    expect(page.locator(".previews img")).to_have_count(2 if mismatch else 1)
    button(page, "게시글 등록").click()
    if mismatch:
        retry = button(page, "남은 사진 1장 다시 첨부")
        expect(retry).to_be_enabled()
        expect(field(page, "제목")).to_have_value("심부름 사진")
        expect(button(page, "게시글 등록")).to_be_disabled()
        assert len(uploads) == 2 and uploads[0] != uploads[1]
        retry.click()
    expect(page).to_have_url(BASE + "/errands/5")
    expect(page.get_by_role("heading", name="심부름 사진")).to_be_visible()
    assert len(saves) == 1 and len(uploads) == (3 if mismatch else 1)
    if mismatch:
        assert uploads[1] == uploads[2]


def different_receipt(page, handlers):
    upload(page, handlers, mismatch=True)


def large_photo(page, handlers):
    upload(page, handlers, mismatch=False)


run(lost_delete, errand_delete, still_present, different_receipt, large_photo)
