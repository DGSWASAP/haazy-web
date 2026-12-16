"""Notice list, detail and editor with local responses and exact server IDs."""
from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run

ID = 9007199254740993
LIST = "/api/notices"
WRITE = "/api/admin/notices"
STAMP = "2026-12-01T09:00:00Z"
ITEM = {"id": ID, "title": "점검 안내", "content": "첫 안내", "createdAt": STAMP, "updatedAt": STAMP}


def list_fixture(handlers, rows):
    handlers["GET", LIST] = lambda route: route.fulfill(json={
        "page": 0, "size": 20, "totalPages": int(bool(rows)), "totalElements": len(rows),
        "content": rows, "hasNext": False,
    })
    handlers["GET", f"{LIST}/{ID}"] = lambda route: route.fulfill(json=rows[0])


def read_only(page, handlers):
    list_fixture(handlers, [ITEM])
    login(page, "/notices")
    link = page.locator(f'main a[href="/notices/{ID}"]')
    expect(link).to_contain_text("점검 안내")
    expect(page.get_by_role("link", name="공지 작성")).to_have_count(0)
    link.press("Enter")
    expect(page.get_by_text("첫 안내", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="수정", exact=True)).to_have_count(0)
    expect(button(page, "삭제")).to_have_count(0)


def edit_and_delete(page, handlers):
    rows, writes = [], []
    list_fixture(handlers, rows)

    def save(route):
        data = route.request.post_data_json
        writes.append((route.request.method, data))
        rows[:] = [{**ITEM, **data}]
        route.fulfill(json=rows[0])

    def remove(route):
        rows.clear()
        writes.append(("DELETE", None))
        route.fulfill(status=204)

    handlers["POST", WRITE] = save
    handlers["PUT", f"{WRITE}/{ID}"] = save
    handlers["DELETE", f"{WRITE}/{ID}"] = remove
    login(page, "/notices")
    page.get_by_role("link", name="공지 작성").press("Enter")
    field(page, "제목").fill("  점검 안내  ")
    page.get_by_role("textbox", name="본문", exact=True).fill("  첫 안내  ")
    button(page, "저장").click()
    expect(page).to_have_url(f"{BASE}/notices/{ID}")
    expect(page.get_by_text("첫 안내", exact=True)).to_be_visible()
    page.get_by_role("link", name="수정", exact=True).press("Enter")
    expect(field(page, "제목")).to_have_value("점검 안내")
    page.get_by_role("textbox", name="본문", exact=True).fill("바뀐 안내")
    button(page, "저장").press("Enter")
    expect(page.get_by_text("바뀐 안내", exact=True)).to_be_visible()
    page.on("dialog", lambda dialog: dialog.accept())
    button(page, "삭제").click()
    expect(page).to_have_url(BASE + "/notices")
    expect(page.get_by_role("link", name="공지 작성")).to_be_visible()
    assert writes == [
        ("POST", {"title": "점검 안내", "content": "첫 안내"}),
        ("PUT", {"title": "점검 안내", "content": "바뀐 안내"}),
        ("DELETE", None),
    ], writes


def mismatched_update(page, handlers):
    list_fixture(handlers, [ITEM])
    handlers["PUT", f"{WRITE}/{ID}"] = lambda route: route.fulfill(
        json={**ITEM, **route.request.post_data_json, "id": ID - 1},
    )
    login(page, f"/notices/{ID}/edit")
    page.get_by_role("textbox", name="본문", exact=True).fill("저장 대기")
    button(page, "저장").click()
    expect(page.locator("form [role=alert]")).to_contain_text("공지 저장 결과를 확인하지 못했습니다")
    expect(page.get_by_role("textbox", name="본문", exact=True)).to_have_value("저장 대기")
    expect(page).to_have_url(f"{BASE}/notices/{ID}/edit")


run(read_only)
run(edit_and_delete, mismatched_update, admin=True)
