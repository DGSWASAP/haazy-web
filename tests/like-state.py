"""Verify a like and unlike after a response is lost, using only local state."""
import re

from playwright.sync_api import expect

from isolated_web import button, login, run

LIKES = "/community/posts/6/likes"


def open_post(page, handlers):
    writes = []
    state = {"liked": False, "available": True}

    def membership(route):
        if not state["available"]:
            return route.fulfill(status=503, json={})
        route.fulfill(json={"likedByMe": state["liked"]})

    handlers["GET", LIKES + "/me"] = membership
    handlers["GET", LIKES + "/count"] = lambda r: r.fulfill(json={"count": 10 + int(state["liked"])})
    login(page, "/community")
    page.locator('main a[href="/community/6"]').first.click()
    toggle = page.get_by_role("button", name=re.compile("^좋아요"))
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(toggle).to_contain_text("10")
    return state, toggle, writes


def confirmed_after_loss(page, handlers):
    state, toggle, writes = open_post(page, handlers)

    def apply(route):
        writes.append(route.request.method)
        state["liked"] = route.request.method == "POST"
        route.abort()

    handlers["POST", LIKES] = handlers["DELETE", LIKES] = apply
    toggle.press("Enter")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(toggle).to_contain_text("11")
    expect(page.locator("main [role=alert]")).to_have_count(0)
    state["available"] = False
    toggle.click()
    retry = button(page, "다시 시도")
    expect(retry).to_be_enabled()
    expect(toggle).to_have_count(0)
    state["available"] = True
    retry.click()
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(toggle).to_contain_text("10")
    expect(page.locator("main [role=alert]")).to_have_count(0)
    assert writes == ["POST", "DELETE"]


def retry_when_unchanged(page, handlers):
    state, toggle, writes = open_post(page, handlers)

    def apply(route):
        writes.append(route.request.method)
        if len(writes) == 1:
            return route.fulfill(status=503, json={})
        state["liked"] = True
        route.fulfill(status=204)

    handlers["POST", LIKES] = apply
    toggle.click()
    expect(page.locator("main [role=alert]")).to_contain_text("좋아요 변경")
    expect(toggle).to_have_attribute("aria-pressed", "false")
    assert writes == ["POST"]
    toggle.press("Enter")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(page.locator("main [role=alert]")).to_have_count(0)
    assert writes == ["POST", "POST"]


run(confirmed_after_loss, retry_when_unchanged)
