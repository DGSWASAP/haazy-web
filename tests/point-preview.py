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


def presets(page, handlers):
    login(page, "/me")
    page.get_by_role("link", name="내 포인트", exact=True).press("Enter")
    page.get_by_text("포인트 충전 체험", exact=True).press("Enter")
    amount = field(page, "체험 포인트")
    group = page.get_by_role("group", name="체험 금액 빠른 입력")
    button(group, "+1,000").press("Enter")
    expect(amount).to_have_value("1000")
    button(group, "+5,000").click()
    button(group, "+10,000").press("Space")
    expect(amount).to_have_value("16000")
    expect(page.get_by_text("입력 금액 16,000 P", exact=True)).to_have_count(1)
    expect(page.get_by_text("체험 포인트 0 P", exact=False)).to_be_visible()
    amount.fill("123")
    expect(page.get_by_text("입력 금액 16,000 P", exact=True)).to_have_count(0)
    button(group, "+1,000").click()
    expect(amount).to_have_value("1123")
    button(page, "체험 포인트 추가").press("Enter")
    expect(page.get_by_text("체험 포인트 1,123 P", exact=False)).to_be_visible()
    page.reload()
    page.get_by_text("포인트 충전 체험", exact=True).click()
    expect(page.get_by_text("체험 포인트 1,123 P", exact=False)).to_be_visible()
    expect(amount).to_have_value("")


def invalid_preset(page, handlers):
    open_preview(page)
    amount = field(page, "체험 포인트")
    for invalid in ["-1", "0.5", "9007199254740991"]:
        amount.fill(invalid)
        expect(button(page, "+1,000")).to_be_disabled()
        expect(amount).to_have_value(invalid)
    amount.fill("")
    amount.press("-")
    expect(button(page, "+1,000")).to_be_disabled()
    amount.press("Backspace")
    expect(button(page, "+1,000")).to_be_enabled()
    amount.fill("9007199254739991")
    expect(button(page, "+1,000")).to_be_enabled()
    expect(button(page, "+5,000")).to_be_disabled()
    expect(page.get_by_text("체험 포인트 0 P", exact=False)).to_be_visible()


def admin_has_no_preview(page, handlers):
    login(page, "/me/points")
    expect(page.get_by_role("link", name="회원 포인트 충전")).to_be_visible()
    expect(page.get_by_text("포인트 충전 체험", exact=True)).to_have_count(0)
    expect(page.get_by_role("group", name="체험 금액 빠른 입력")).to_have_count(0)


run(two_tabs, failed_read_before_add, presets, invalid_preset)
run(admin_has_no_preview, admin=True)
