"""Exercise editing and deleting individual comments using held local responses."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, login, run

COMMENTS = "/community/posts/6/comments"
MINE = {"id": 31, "content": "먼저 쓴 댓글", "authorId": DEMO[PROFILE]["json"]["id"]}
OTHER = {"id": 32, "content": "다른 댓글"}


def open_edit(row):
    row.locator("details summary").click()
    return row.locator("input[name=content]")


def edit_delete(page, handlers):
    rows = [MINE.copy(), OTHER]
    held = []
    path = COMMENTS + "/31"
    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=rows)
    handlers["PATCH", path] = held.append
    handlers["DELETE", path] = held.append
    page.on("dialog", lambda dialog: dialog.accept())
    login(page, "/community/6")
    row = page.locator(".comment").first
    edit = open_edit(row)
    remove = button(row, "삭제")
    save = button(row, "저장")
    edit.fill("수정할 댓글")
    with page.expect_request(BASE + path):
        save.press("Enter")
    expect(remove).to_be_disabled()
    expect(button(page.locator(".comment").last, "답글 보기")).to_be_enabled()
    held.pop().fulfill(status=503, json={})
    expect(remove).to_be_enabled()
    expect(edit).to_have_value("수정할 댓글")
    with page.expect_request(BASE + path):
        remove.press("Enter")
    expect(save).to_be_disabled()
    expect(edit).not_to_be_editable()
    held.pop().fulfill(status=503, json={})
    expect(save).to_be_enabled()
    expect(edit).to_have_value("수정할 댓글")
    with page.expect_request(BASE + path):
        save.click()
    rows[0]["content"] = held[0].request.post_data_json["content"]
    held.pop().fulfill(json=rows[0])
    expect(row.locator("p").first).to_have_text("수정할 댓글")
    expect(row.get_by_role("alert")).to_have_count(0)


def collapse_edit(page, handlers):
    thread = COMMENTS + "/32/replies"
    replies = [{**MINE, "parentId": 32}]
    reads = []

    def load(route):
        reads.append(1)
        route.fulfill(json=replies)

    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=[OTHER])
    handlers["GET", thread] = load
    login(page, "/community/6")
    button(page, "답글 보기").click()
    row = page.locator(".comment .comment")
    edit = open_edit(row)
    edit.fill("고치는 중인 답글")
    button(page, "답글 닫기").click()
    expect(row).not_to_be_visible()
    replies.append({"id": 39, "parentId": 32, "content": "새로 달린 답글"})
    button(page, "답글 보기").press("Enter")
    expect(page.get_by_text("새로 달린 답글", exact=True)).to_be_visible()
    expect(edit.first).to_be_visible()
    expect(edit.first).to_have_value("고치는 중인 답글")
    assert len(reads) == 2


run(edit_delete, collapse_edit)
