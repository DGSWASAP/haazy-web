"""Cancel only the selected draft with fixture comments and held updates."""
from isolated_web import BASE, DEMO, PROFILE, button, expect, field, login, run

COMMENTS = "/community/posts/6/comments"
MINE = {"id": 61, "content": "원문", "authorId": DEMO[PROFILE]["json"]["id"]}
OTHER = {"id": 63, "content": "다른 댓글", "authorId": 9007199254740993}
REPLY = {**MINE, "id": 62, "content": "답글 원문", "parentId": OTHER["id"]}


def open_editor(row, label="댓글 내용"):
    summary = row.locator("details summary")
    summary.press("Enter")
    editor = field(row, label)
    expect(editor).to_be_editable()
    return summary, editor


def drafts(page, handlers):
    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=[MINE, OTHER])
    handlers["GET", COMMENTS + "/63/replies"] = lambda r: r.fulfill(json=[REPLY])
    login(page, "/community/6")
    original = field(page, "댓글")
    original.fill("새 댓글 초안")
    row = page.locator(".comment").first
    summary, edit = open_editor(row)
    edit.fill("수정 중")
    summary.press("Enter")
    expect(edit).not_to_be_visible()
    summary.press("Enter")
    expect(edit).to_have_value("수정 중")
    parent = page.locator(".comment").nth(1)
    expect(parent.locator("details")).to_have_count(0)
    button(parent, "답글 보기").click()
    reply = parent.locator(".comment")
    second, reply_edit = open_editor(reply, "답글 내용")
    field(parent, "답글").fill("새 답글 초안")
    reply_edit.fill("답글 수정 중")
    button(reply, "답글 수정 취소").press("Enter")
    expect(second).to_be_focused()
    expect(reply_edit).not_to_be_visible()
    second.click()
    expect(reply_edit).to_have_value(REPLY["content"])
    expect(edit).to_have_value("수정 중")
    button(row, "댓글 수정 취소").click()
    expect(summary).to_be_focused()
    expect(edit).not_to_be_visible()
    summary.press("Enter")
    expect(edit).to_have_value(MINE["content"])
    expect(field(parent, "답글")).to_have_value("새 답글 초안")
    expect(original).to_have_value("새 댓글 초안")


def failures(page, handlers):
    held = []
    path = COMMENTS + "/61"
    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=[MINE])
    handlers["PATCH", path] = held.append
    handlers["DELETE", path] = held.append
    page.on("dialog", lambda dialog: dialog.accept())
    login(page, "/community/6")
    row = page.locator(".comment")
    summary, edit = open_editor(row)
    alert = row.get_by_role("alert")
    cancel = button(row, "댓글 수정 취소")
    for action in ["저장", "삭제"]:
        edit.fill("수정 중")
        with page.expect_request(BASE + path):
            button(row, action).click()
        expect(cancel).to_be_disabled()
        expect(edit).not_to_be_editable()
        held.pop().fulfill(status=503, json={"message": action + " 실패"})
        expect(alert).to_be_visible()
        expect(cancel).to_be_enabled()
        expect(edit).to_have_value("수정 중")
        cancel.press("Enter")
        expect(summary).to_be_focused()
        expect(alert).to_have_count(0 if action == "저장" else 1)
        summary.click()
        expect(edit).to_have_value(MINE["content"])


def latest_text(page, handlers):
    rows = [MINE.copy(), {**MINE, "id": 67, "content": "옆 댓글"}]

    def change(route):
        rows[0]["content"] = "최근에 갱신된 원문"
        rows[1]["content"] = route.request.post_data_json["content"]
        route.fulfill(json=rows[1])

    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=rows)
    handlers["PATCH", COMMENTS + "/67"] = change
    login(page, "/community/6")
    first, second = page.locator(".comment").first, page.locator(".comment").last
    summary, edit = open_editor(first)
    edit.fill("작성 중")
    _, next_edit = open_editor(second)
    next_edit.fill("수정 후")
    next_edit.press("Enter")
    expect(second.locator("p").first).to_have_text("수정 후")
    expect(first.locator("p").first).to_have_text("최근에 갱신된 원문")
    expect(edit).to_have_value("작성 중")
    button(first, "댓글 수정 취소").press("Enter")
    summary.press("Enter")
    expect(edit).to_have_value("최근에 갱신된 원문")


run(drafts, failures, latest_text)
