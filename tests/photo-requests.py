"""Exercise authenticated photo reads with two synthetic accounts on Vite preview."""

import json
import os
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

HOST = "127.0.0.1:" + os.getenv("HAAZY_PHOTO_TEST_PORT", "4174")
BASE = "http://" + HOST
DEMO = Path(__file__).resolve().parents[1] / "demo"
RESPONSES = json.loads((DEMO / "responses.json").read_text())
PHOTO = "/api/errands/6/photos/1"
ERRAND = "/api/errands/6"
CARD = 'a[href="/errands/6"] img.itempic'
PHOTOS = {
    "a": DEMO / "media" / RESPONSES[PHOTO]["media"],
    "b": DEMO / "media" / RESPONSES["/community/posts/6/photos/5"]["media"],
}


def check_gallery_responses(page, detail_path, photo_path):
    photo_url = BASE + photo_path
    gallery = page.locator(".article .gallery")
    for response in (
        {"path": PHOTOS["b"], "content_type": "application/octet-stream"},
        {"body": b"", "content_type": "image/jpeg"},
        {"body": bytes(5 * 1024 * 1024 + 1), "content_type": "image/jpeg"},
    ):
        page.route(photo_url, lambda route: route.fulfill(**response), times=1)
        with page.expect_response(photo_url) as received:
            page.goto(BASE + detail_path)
        assert received.value.status == 200
        expect(gallery.get_by_text("사진을 열 수 없어요.")).to_be_visible()
        expect(gallery.locator(".photo-open")).to_have_count(0)

    page.route(photo_url, lambda route: route.fulfill(path=PHOTOS["b"], content_type="image/jpeg"), times=1)
    page.goto(BASE + detail_path)
    thumb = gallery.locator('.photo-open img[src^="blob:"]')
    expect(thumb).to_be_visible()
    page.wait_for_function('document.querySelector(".gallery img")?.naturalWidth > 0')
    thumb.click()
    viewer = page.get_by_role("dialog")
    expect(viewer.locator("img")).to_have_attribute("src", thumb.get_attribute("src"))
    viewer.get_by_role("button", name="사진 닫기").click()
    expect(viewer).to_have_count(0)


def run(browser):
    context = browser.new_context(locale="ko-KR", viewport={"width": 1440, "height": 960}, service_workers="block")
    requests = Counter()
    pending = []
    deleted = False
    context.add_init_script("""(() => {
      window.revokedPhotoUrls = [];
      const revoke = URL.revokeObjectURL.bind(URL);
      URL.revokeObjectURL = (url) => { revokedPhotoUrls.push(url); revoke(url); };
    })()""")

    def fixture(route):
        nonlocal deleted
        request = route.request
        url = urlsplit(request.url)
        if url.scheme != "http" or url.netloc != HOST:
            return route.abort()
        account = request.headers.get("authorization", "")[-1:]
        if url.path == "/auth/user/login" and request.method == "POST":
            account = request.post_data_json["email"].split("@")[0]
            assert account in PHOTOS
            return route.fulfill(json={"accessToken": "test-" + account})
        if url.path == PHOTO and request.method == "DELETE":
            assert account == "b"
            deleted = True
            return route.fulfill(status=204)
        if request.method != "GET":
            return route.abort()
        if url.path == PHOTO:
            assert account in PHOTOS
            requests[account] += 1
            if account == "a" and requests[account] == 1:
                pending.append(route)
                return
            if account == "b" and requests[account] == 1:
                return route.fulfill(status=403, json={"message": "합성 접근 거부"})
            if deleted:
                return route.fulfill(status=404, json={"message": "합성 삭제 사진"})
            return route.fulfill(path=PHOTOS[account], content_type="image/jpeg")
        if request.resource_type == "fetch":
            key = url.path + ("?" + url.query if url.query else "")
            record = RESPONSES.get(key, {})
            if "media" in record:
                return route.fulfill(path=DEMO / "media" / record["media"], content_type=record["type"])
            body = record.get("json", {})
            if url.path == "/api/users/me" and account == "b":
                body = {**body, "id": 102, "nickname": "합성 회원 B"}
            if url.path == ERRAND and deleted:
                body = {**body, "photos": []}
            return route.fulfill(json=body)
        return route.continue_()

    context.route("**/*", fixture)
    page = context.new_page()

    def login(account):
        expect(page.get_by_label("학교 이메일")).to_be_editable()
        page.get_by_label("학교 이메일").fill(f"{account}@dgsw.hs.kr")
        page.get_by_label("비밀번호", exact=True).fill("demo-only")
        page.get_by_role("button", name="로그인", exact=True).click()
        expect(page.locator(CARD)).to_have_count(2)

    page.goto(BASE + "/login")
    with page.expect_request(BASE + PHOTO):
        login("a")
    pending[0].fulfill(path=PHOTOS["a"], content_type="image/jpeg")
    originals = page.locator(CARD + '[src^="blob:"]')
    expect(originals).to_have_count(2)
    urls = originals.evaluate_all("imgs => imgs.map(img => img.src)")
    assert len(set(urls)) == 2
    assert requests == {"a": 1}
    page.get_by_role("button", name="로그아웃", exact=True).click()
    expect(page.get_by_label("학교 이메일")).to_be_editable()
    page.wait_for_function("urls => urls.every(url => revokedPhotoUrls.includes(url))", arg=urls)

    # The same URL is denied for B once, then returns distinct bytes in detail.
    with page.expect_response(lambda r: r.url == BASE + PHOTO and r.status == 403):
        login("b")
    expect(originals).to_have_count(0)
    page.locator('a[href="/errands/6"]').first.click()
    expect(page.locator(".gallery img")).to_have_count(1)
    page.wait_for_function('document.querySelector(".gallery img")?.naturalWidth === 700')
    assert requests["b"] == 2
    check_gallery_responses(page, "/lost/2", "/lost/items/2/photos/1")
    check_gallery_responses(page, "/errands/6", PHOTO)
    page.get_by_role("link", name="수정", exact=True).click()
    expect(page.locator(".gallery img")).to_have_count(1)
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="등록한 1번 사진 삭제", exact=True).click()
    expect(page.locator(".gallery img")).to_have_count(0)
    page.goto(BASE + "/errands/6")
    expect(page.locator(".article .gallery")).to_be_attached()
    expect(page.locator(".gallery img")).to_have_count(0)
    assert deleted and requests["b"] == 3
    context.close()
    print("PASS errand/lost photo MIME and size, valid images, overlap, cleanup, two accounts, 403 and deletion", flush=True)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    run(browser)
    browser.close()
