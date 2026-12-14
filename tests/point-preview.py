"""Preview points are a local counter. No points API writes or connected accounts."""
from playwright.sync_api import expect

from isolated_web import button, field, login, run


def open_preview(page):
    login(page, "/me/points")
    page.get_by_text("포인트 충전 체험", exact=True).click()
    expect(page.get_by_text("체험 포인트 0 P", exact=False)).to_be_visible()


def add(page, amount):
    field(page, "체험 포인트").fill(str(amount))
    button(page, "체험 포인트 추가").click()


def two_tabs(page, handlers):
    other = page.context.new_page()
    errors = []
    other.on("pageerror", lambda e: errors.append(type(e).__name__))
    try:
        open_preview(page)
        open_preview(other)
        add(page, 12)
        expect(page.get_by_text("체험 포인트 12 P", exact=False)).to_be_visible()
        add(other, 7)
        for tab in (other, page):
            expect(tab.get_by_text("체험 포인트 19 P", exact=False)).to_be_visible()
            expect(tab.get_by_text("사용 가능", exact=True)).to_be_visible()
        assert not errors
    finally:
        other.close()


def failed_read_before_add(page, handlers):
    page.add_init_script("""const get = Storage.prototype.getItem;
        Storage.prototype.getItem = function(key) {
          if (window.previewReadFails && key.startsWith('haazy.point-preview.')) throw new Error('fixture');
          return get.call(this, key);
        };""")
    open_preview(page)
    add(page, 8)
    expect(page.get_by_text("체험 포인트 8 P", exact=False)).to_be_visible()
    page.evaluate("window.previewReadFails = true")
    add(page, 4)
    expect(page.locator("main [role=alert]")).to_be_visible()
    expect(field(page, "체험 포인트")).to_have_value("4")
    page.evaluate("window.previewReadFails = false")
    add(page, 4)
    expect(page.get_by_text("체험 포인트 12 P", exact=False)).to_be_visible()


run(two_tabs, failed_read_before_add)
