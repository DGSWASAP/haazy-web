"""Confirm changed inquiry answers before writing. All data and permissions are fixtures."""
from isolated_web import BASE, button, expect, field, login, run

ID = 9007199254740993
PATH = f"/admin/inquiries/{ID}"
API = "/api" + PATH
SAVE = "처리 결과 저장"
REVIEW = "문의 변경 확인"


def start(page, handlers):
    reads, writes = [], []
    record = {"id": ID, "title": "합성 문의", "content": "질문입니다.", "status": "OPEN",
              "answer": "기존 답변", "updatedAt": "2026-01-02T11:00:00"}

    def load(route):
        reads.append(route.request.url)
        route.fulfill(json=record)

    def patch(route):
        writes.append(route.request.post_data_json)
        record.update(writes[-1])
        route.fulfill(json=record)

    handlers["GET", API] = load
    handlers["PATCH", API] = patch
    login(page, PATH)
    page.get_by_role("combobox", name="처리 상태", exact=True).select_option("ANSWERED")
    page.get_by_role("textbox", name="답변", exact=True).fill("작성 중인 답변")
    return record, reads, writes


def check_review(page, latest):
    panel = page.get_by_role("region", name=REVIEW)
    expect(panel).to_be_focused()
    expect(panel).to_contain_text(latest)
    expect(page.get_by_role("combobox", name="처리 상태", exact=True)).to_have_value("ANSWERED")
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_value("작성 중인 답변")
    expect(button(page, SAVE)).to_be_disabled()


def keep_draft(page, handlers):
    record, reads, writes = start(page, handlers)
    record.update(answer="동료의 새 답변")
    button(page, SAVE).press("Enter")
    check_review(page, "동료의 새 답변")
    assert len(reads) == 2 and not writes
    button(page, "작성하던 내용 유지").press("Enter")
    expect(page.get_by_role("combobox", name="처리 상태", exact=True)).to_be_focused()
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_value("작성 중인 답변")
    assert not writes
    record.update(status="CLOSED")
    button(page, SAVE).press("Enter")
    check_review(page, "종료")
    button(page, "작성하던 내용 유지").press("Enter")
    button(page, SAVE).press("Enter")
    expect(page.get_by_text("처리 결과를 저장했어요.")).to_be_visible()
    assert writes == [{"status": "ANSWERED", "answer": "작성 중인 답변"}]
    assert reads == [BASE + API] * 4


def use_latest(page, handlers):
    record, reads, writes = start(page, handlers)
    record.update(updatedAt="2026-01-02T11:01:00")
    button(page, SAVE).click()
    check_review(page, "기존 답변")
    button(page, "최신 내용으로 바꾸기").press("Enter")
    expect(page.get_by_role("combobox", name="처리 상태", exact=True)).to_have_value("OPEN")
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_value("기존 답변")
    expect(button(page, SAVE)).to_be_enabled()
    assert not writes and len(reads) == 2


def retry_or_deny(page, handlers):
    record, reads, writes = start(page, handlers)
    handlers["GET", API] = lambda r: r.fulfill(status=503, json={})
    button(page, SAVE).click()
    expect(page.locator("main form [role=alert]")).to_be_visible()
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_value("작성 중인 답변")
    handlers["GET", API] = lambda r: r.fulfill(json={**record, "id": ID + 1})
    button(page, SAVE).click()
    expect(page.locator("main form [role=alert]")).to_contain_text("신고·문의")
    handlers["GET", API] = lambda r: r.fulfill(status=403, json={})
    button(page, SAVE).click()
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_count(0)
    expect(page.get_by_text("합성 문의", exact=True)).to_have_count(0)
    handlers["GET", API] = lambda r: r.fulfill(json={**record, "answer": "다시 확인"})
    button(page, "다시 시도").press("Enter")
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_value("다시 확인")
    assert not writes


def leave(page):
    if page.viewport_size["width"] < 900:
        button(page, "메뉴 열기").click()
    page.locator('.sidebar a[href="/settings"]').press("Enter")
    expect(page.locator(".settingslayout")).to_be_visible()


def exit_before_write(page, handlers):
    _, _, writes = start(page, handlers)
    pending = []
    handlers["GET", API] = pending.append
    with page.expect_request(BASE + API):
        button(page, SAVE).press("Enter")
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_be_disabled()
    with page.expect_event("requestfailed", predicate=lambda r: r.url == BASE + API):
        leave(page)
    pending.pop().abort()
    assert not writes


def revisit_while_saving(page, handlers):
    record, reads, _ = start(page, handlers)
    pending = []
    handlers["PATCH", API] = pending.append
    with page.expect_request(lambda r: r.method == "PATCH"):
        button(page, SAVE).press("Enter")
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_be_disabled()
    leave(page)
    page.go_back()
    expect(page.locator("main [role=status]").first).to_contain_text("불러오는 중")
    assert len(reads) == 2 and len(pending) == 1
    record.update(pending[0].request.post_data_json)
    pending[0].fulfill(json=record)
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_have_value("작성 중인 답변")
    assert len(reads) == 3 and len(pending) == 1


def changed_login(page, handlers):
    record, _, writes = start(page, handlers)
    pending = []
    handlers["GET", API] = pending.append
    with page.expect_request(BASE + API):
        button(page, SAVE).click()
    expect(page.get_by_role("textbox", name="답변", exact=True)).to_be_disabled()
    page.evaluate("sessionStorage.clear()")
    pending.pop().fulfill(json=record)
    expect(field(page, "학교 이메일")).to_be_visible()
    assert not writes


run(keep_draft, use_latest, retry_or_deny, exit_before_write, revisit_while_saving, changed_login, admin=True)
