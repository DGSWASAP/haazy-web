"""Exercise the home poster controls in the isolated build with a browser clock."""
from playwright.sync_api import expect

from isolated_web import button, login, run


def show(page, number):
    poster = page.locator(".posterthumb img")
    expect(poster).to_have_attribute("src", f"/brand/poster-{number}.webp")
    poster.evaluate("img => img.decode()")
    expect(page.locator("#poster-description")).to_contain_text(f"9장 중 {number}번째")
    expect(page.locator(".posternav small")).to_have_text(f"{number} / 9")
    # Let the browser deliver intersection and image-load events before the next tick.
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r())))")


def autoplay(page, handlers):
    page.clock.install()
    login(page, "/login")
    poster = button(page, "포스터 크게 보기")
    panel = page.locator(".posterpanel")
    expect(poster).to_be_visible()
    # Wait for the stacked feed before advancing past the API timeout.
    expect(page.locator(".homestream .postrow").first).to_be_visible()
    expect(page.locator(".homestream [aria-busy=true], .homestream [role=status]")).to_have_count(0)
    if page.viewport_size["width"] < 700:
        expect(poster).not_to_be_in_viewport()
        page.clock.fast_forward(12000)
        expect(poster.locator("img")).not_to_have_attribute("src")
    panel.scroll_into_view_if_needed()
    show(page, 3)
    expect(page.locator("#poster-description")).to_have_attribute("aria-live", "off")
    initial = panel.bounding_box()
    poster.hover()
    page.clock.fast_forward(6000)
    show(page, 3)
    page.mouse.move(1, 1)
    show(page, 3)
    for index in (4, 5, 6, 7, 8, 9, 1, 2, 3):
        page.clock.fast_forward(6000)
        show(page, index)
        assert panel.bounding_box() == initial

    page.evaluate("""() => {
        Object.defineProperty(document, "hidden", {value: true, configurable: true});
        document.dispatchEvent(new Event("visibilitychange"));
    }""")
    page.clock.fast_forward(10000)
    show(page, 3)
    page.evaluate("delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))")
    page.clock.fast_forward(6000)
    show(page, 4)

    button(page, "포스터 자동 넘김 정지").click()
    page.mouse.move(1, 1)
    page.clock.fast_forward(6000)
    show(page, 4)
    button(page, "포스터 자동 넘김 시작").press("Enter")
    expect(button(page, "포스터 자동 넘김 정지")).to_be_visible()
    show(page, 4)
    page.clock.fast_forward(6000)
    show(page, 5)
    page.keyboard.press("Tab")
    expect(button(page, "이전 포스터")).to_be_focused()
    expect(page.locator("#poster-description")).to_have_attribute("aria-live", "polite")
    page.clock.fast_forward(6000)
    show(page, 5)
    page.keyboard.press("Enter")
    show(page, 4)
    poster.press("Enter")
    page.clock.fast_forward(6000)
    expect(page.get_by_role("dialog", name="홍보 포스터 4번")).to_be_visible()
    page.keyboard.press("Escape")
    expect(poster).to_be_focused()


def motion_and_size(page, handlers):
    page.emulate_media(reduced_motion="reduce")
    page.clock.install()
    login(page, "/")
    page.mouse.move(1, 1)
    page.locator(".posterpanel").scroll_into_view_if_needed()
    show(page, 3)
    page.clock.fast_forward(6000)
    show(page, 3)
    button(page, "다음 포스터").press("Enter")
    show(page, 4)
    page.emulate_media(reduced_motion="no-preference")
    button(page, "포스터 자동 넘김 시작").press("Enter")
    expect(button(page, "포스터 자동 넘김 정지")).to_be_visible()
    show(page, 4)
    page.clock.fast_forward(6000)
    show(page, 5)
    page.emulate_media(reduced_motion="reduce")
    expect(button(page, "포스터 자동 넘김 시작")).to_be_visible()
    page.clock.fast_forward(6000)
    show(page, 5)
    if page.viewport_size["width"] == 1440:
        for width in (701, 901, 1160, 1161):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.locator(".posternav").evaluate("""el =>
                el.firstChild.offsetHeight < el.querySelector('button').offsetHeight &&
                el.lastChild.offsetHeight === el.querySelector('button').offsetHeight &&
                el.scrollWidth <= el.clientWidth""")


run(autoplay, motion_and_size)
