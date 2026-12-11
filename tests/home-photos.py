"""Verify that actual home image requests follow viewport, focus and photo changes."""

import json
import os
import re
from collections import Counter
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + os.getenv("HAAZY_PREVIEW_PORT", "4173")
POSTS = "/community/posts?page=0&size=8"
PHOTO = "/community/posts/6/photos/5"
REPLACEMENT = "/community/posts/6/photos/6"
ERRAND_PHOTO = "/api/errands/6/photos/1"
POSTER = "/brand/poster-3.webp"
RECORDS = json.loads((Path(__file__).resolve().parents[1] / "demo/responses.json").read_text())


def setup(browser, width=390, height=844):
    context = browser.new_context(viewport={"width": width, "height": height},
                                  reduced_motion="reduce", service_workers="block")
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(BASE + "/") else route.abort())
    page = context.new_page()
    calls = Counter()
    page.on("request", lambda request: calls.update([request.url.removeprefix(BASE)]))
    page.goto(BASE + "/login")
    assert page.locator('meta[name="haazy-fixture"]').count() == 1
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    page.get_by_role("button", name="로그인", exact=True).click()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    expect(page.locator(".homeview .postthumb").first).to_be_attached()
    return context, page, calls


def dimensions(locator):
    box = locator.bounding_box()
    return box["width"], box["height"]


def viewport_and_focus(browser):
    context, page, calls = setup(browser)
    thumb = page.locator(".homeview .postthumb").first
    poster = page.locator(".posterthumb img")
    before_thumb, before_poster = dimensions(thumb), dimensions(poster)
    assert thumb.bounding_box()["y"] > 844 and poster.bounding_box()["y"] > 844
    expect(page.locator('.showcase a[href="/errands/6"] img')).to_have_attribute("src", re.compile("^blob:"))
    assert (calls[ERRAND_PHOTO], calls[PHOTO], calls[POSTER]) == (1, 0, 0), calls
    assert page.evaluate("scrollY") == 0

    with page.expect_response(BASE + PHOTO):
        page.locator('.homeview .postrow[href="/community/6"]').focus()
    expect(page.locator('.homeview .postthumb img[src^="blob:"]').first).to_be_visible()
    expect(page.locator('.homeview .postrow[href="/community/6"]')).to_be_focused()
    page.locator(".posterthumb").scroll_into_view_if_needed()
    expect(poster).to_have_attribute("src", POSTER)
    page.wait_for_function("() => document.querySelector('.posterthumb img').naturalWidth > 0")
    assert calls[PHOTO] == calls[POSTER] == 1
    assert dimensions(thumb) == before_thumb and dimensions(poster) == before_poster
    page.locator(".posterthumb").focus()
    expect(page.locator(".posterthumb")).to_be_focused()
    scroll_before_dialog = page.evaluate("scrollY")
    page.keyboard.press("Enter")
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_have_count(0)
    assert page.evaluate("scrollY") == scroll_before_dialog
    context.close()
    print("PASS mobile real fetch on focus/scroll, eager errand, fixed image boxes and dialog scroll", flush=True)

    for width, height in [(1440, 960), (390, 1800)]:
        context, page, calls = setup(browser, width, height)
        expect(page.locator(".posterthumb img")).to_have_attribute("src", POSTER)
        expect(page.locator('.homeview .postthumb img[src^="blob:"]').first).to_be_visible()
        assert calls[POSTER] == calls[PHOTO] == 1
        assert page.evaluate("scrollY") == 0
        context.close()
    print("PASS desktop and already-visible mobile images load without scrolling", flush=True)


def replace_and_fail(browser):
    context, page, calls = setup(browser)
    page.get_by_role("button", name="메뉴 열기").click()
    page.locator('.sidebar a[href="/settings"]').first.click()
    expect(page.get_by_role("heading", name="설정", exact=True)).to_be_visible()
    page.wait_for_timeout(3100)
    pending_posts, pending_photo = [], []
    page.route(BASE + POSTS, lambda route: pending_posts.append(route))
    page.route(BASE + PHOTO, lambda route: pending_photo.append(route))
    with page.expect_request(BASE + POSTS):
        page.go_back()
    thumb = page.locator(".homeview .postthumb").first
    expect(thumb).to_be_attached()
    assert page.evaluate("scrollY") == 0 and calls[PHOTO] == 0
    with page.expect_request(BASE + PHOTO):
        thumb.scroll_into_view_if_needed()
    rows = RECORDS[POSTS]["json"]
    rows = [{**post, "imageUrls": [REPLACEMENT]} if post["id"] == 6 else post for post in rows]
    page.route(BASE + REPLACEMENT, lambda route: route.fulfill(status=404, json={"message": "합성 사진 없음"}))
    with (
        page.expect_event("requestfailed", predicate=lambda req: req.url == BASE + PHOTO),
        page.expect_response(lambda response: response.url == BASE + REPLACEMENT and response.status == 404),
    ):
        pending_posts[0].fulfill(json=rows)
    pending_photo[0].abort()
    expect(thumb.locator("img")).to_have_attribute("src", "/brand/logo.webp")
    assert calls[PHOTO] == calls[REPLACEMENT] == 1
    context.close()
    print("PASS native back keeps deferred placeholder, changed photo aborts old fetch, failed photo keeps fallback", flush=True)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    viewport_and_focus(browser)
    replace_and_fail(browser)
    browser.close()
