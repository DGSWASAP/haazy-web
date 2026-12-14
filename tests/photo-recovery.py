"""Recover the editor's photo count after a lost delete response without clearing the form."""
from playwright.sync_api import expect

from isolated_web import DEMO, ROOT, button, field, login, run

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


run(lost_delete, errand_delete, still_present)
