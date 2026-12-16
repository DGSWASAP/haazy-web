"""A member can confirm when a resolved or dismissed report was processed."""
from isolated_web import BASE, expect, login, run

REPORTS = "/api/users/me/reports"
BIG = 9007199254740993
RECORD = {
    "id": BIG, "targetId": 7, "targetType": "ERRAND", "reason": "처리 일시 확인",
    "createdAt": "2026-11-01T02:13:00Z", "processedAt": "2026-12-31T15:22:01.123456Z",
    "status": "RESOLVED",
}


def open_report(page, handlers, record):
    handlers["GET", REPORTS] = lambda r: r.fulfill(json={
        "page": 0, "size": 20, "totalPages": 1, "totalElements": 1, "hasNext": False, "content": [record],
    })
    handlers["GET", f"{REPORTS}/{BIG}"] = lambda r: r.fulfill(json=record)
    login(page, "/me")
    page.get_by_role("link", name="내 신고", exact=True).press("Enter")
    row = page.locator(f'main a[href="/me/reports/{BIG}"]')
    expect(row.locator("time")).to_have_count(1)
    row.press("Enter")
    expect(page).to_have_url(BASE + f"/me/reports/{BIG}")
    expect(page.locator("main .prose")).to_have_text(record["reason"])


def completed(page, handlers):
    open_report(page, handlers, RECORD)
    expect(page.locator("main .tag")).to_have_text("해결")
    expect(page.locator("main time")).to_have_count(2)
    stamp = page.locator("main time").last
    expect(stamp).to_have_attribute("datetime", RECORD["processedAt"])
    local = page.evaluate("""value => new Date(value).toLocaleString("ko-KR", {
        dateStyle: "long", timeStyle: "short"
    })""", RECORD["processedAt"])
    expect(stamp).to_have_text(local)
    expect(page.locator("main")).to_contain_text("처리 일시 · " + local)
    page.locator("main a.back").press("Enter")
    expect(page).to_have_url(BASE + "/me/reports")
    expect(page.locator("main time")).to_have_count(1)


def dismissed(page, handlers):
    record = {**RECORD, "status": "DISMISSED", "processedAt": "2026-11-01T11:27:58+09:00"}
    open_report(page, handlers, record)
    expect(page.locator("main .tag")).to_have_text("기각")
    expect(page.locator("main time").last).to_have_attribute("datetime", record["processedAt"])


def skip_unconfirmed_time(page, handlers):
    record = {**RECORD, "status": "PENDING"}
    open_report(page, handlers, record)
    expect(page.locator("main .tag")).to_have_text("대기")
    expect(page.locator("main time")).to_have_count(1)
    for value in [None, "0Z", "2026-02-29T16:30:00Z", "2026-12-31T20:30:00"]:
        record.update(status="RESOLVED", processedAt=value)
        page.reload()
        expect(page.locator("main .tag")).to_have_text("해결")
        expect(page.locator("main time")).to_have_count(1)
        expect(page.locator("main")).not_to_contain_text("Invalid Date")


run(completed, dismissed, skip_unconfirmed_time)
