"""Move to a discussion without sending or losing drafts. Count confirmed replies once."""
from isolated_web import BASE, DEMO, PROFILE, button, expect, field, login, run

POST = "/community/posts/6"
COMMENTS = POST + "/comments"
PARENT = 9007199254740995
REPLIES = f"{COMMENTS}/{PARENT}/replies"
ROOT = {"id": PARENT, "content": "다른 학생의 댓글"}
REPLY = {"id": 55, "content": "내 답글", "parentId": PARENT, "authorId": DEMO[PROFILE]["json"]["id"]}
SHORTCUT = "댓글 작성으로 이동"


def setup(page, handlers, comments):
    reads = []

    def load(route):
        reads.append(route.request.url)
        route.fulfill(json=comments)

    handlers["GET", POST] = lambda r: r.fulfill(json={
        **DEMO[POST]["json"], "title": "긴 제목" * 25, "content": "학교 소식\n" * 100,
        "commentsCount": 25,
    })
    handlers["GET", COMMENTS] = load
    login(page, "/community/6")
    shortcut = button(page, SHORTCUT)
    expect(shortcut).to_have_accessible_description(f"{len(comments)}개")
    expect(shortcut).to_be_in_viewport()
    return shortcut, reads


def jump_and_submit(page, handlers):
    pending, comments = [], []
    handlers["POST", COMMENTS] = pending.append
    shortcut, reads = setup(page, handlers, comments)
    target = field(page, "댓글")
    shortcut.press("Enter")
    expect(target).to_be_focused()
    expect(target).to_be_in_viewport()
    target.fill("임시 댓글")
    shortcut.click()
    expect(target).to_have_value("임시 댓글")
    expect(target).to_be_focused()
    assert len(reads) == 1 and not pending
    with page.expect_request(BASE + COMMENTS):
        button(page, "댓글 등록").press("Enter")
    expect(shortcut).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(shortcut).to_be_enabled()
    shortcut.press("Enter")
    expect(target).to_have_value("임시 댓글")
    with page.expect_request(BASE + COMMENTS):
        button(page, "댓글 등록").press("Enter")
    expect(shortcut).to_be_disabled()
    comments.append({"id": 71, "content": "임시 댓글"})
    pending.pop().fulfill(json=comments[-1])
    expect(shortcut).to_have_accessible_description("1개")
    expect(target).to_have_value("")
    assert len(reads) == 2


def update_thread(page, handlers):
    replies = [REPLY]
    calls = []

    def load(route):
        calls.append(1)
        route.fulfill(json=replies)

    handlers["GET", REPLIES] = load
    shortcut, reads = setup(page, handlers, [ROOT, REPLY])
    button(page, "답글 보기").press("Enter")
    expect(page.get_by_text("내 답글", exact=True)).to_be_visible()
    expect(shortcut).to_have_accessible_description("2개")
    field(page, "답글").fill("완성 전")
    shortcut.press("Enter")
    expect(field(page, "댓글")).to_be_focused()
    expect(field(page, "답글")).to_have_value("완성 전")
    button(page, "답글 닫기").press("Enter")
    replies.append({"id": 56, "content": "새 답글", "parentId": PARENT})
    button(page, "답글 보기").press("Enter")
    expect(shortcut).to_have_accessible_description("3개")
    page.on("dialog", lambda d: d.accept())

    def deleted(route):
        replies.pop(0)
        route.fulfill(status=204)

    handlers["DELETE", REPLIES + "/55"] = deleted
    button(page.locator(".comment .comment").first, "삭제").press("Enter")
    expect(page.get_by_text("내 답글", exact=True)).to_have_count(0)
    expect(shortcut).to_have_accessible_description("2개")
    assert len(reads) == 1 and len(calls) == 3


def read_order(page, handlers):
    new_root = {"id": 77, "content": "새 댓글"}
    new_reply = {"id": 78, "parentId": PARENT, "content": "최신 답글"}
    shortcut, _ = setup(page, handlers, [ROOT, REPLY])
    handlers["POST", COMMENTS] = lambda r: r.fulfill(json=new_root)
    delayed = []
    handlers["GET", COMMENTS] = delayed.append
    field(page, "댓글").fill(new_root["content"])
    with page.expect_request(lambda r: r.method == "GET" and r.url == BASE + COMMENTS):
        button(page, "댓글 등록").press("Enter")
    handlers["GET", REPLIES] = lambda r: r.fulfill(json=[REPLY, new_reply])
    button(page, "답글 보기").press("Enter")
    expect(shortcut).to_have_accessible_description("3개")
    delayed.pop().fulfill(json=[ROOT, REPLY, new_root])
    expect(page.get_by_text("새 댓글", exact=True)).to_be_visible()
    expect(shortcut).to_have_accessible_description("4개")

    button(page, "답글 닫기").press("Enter")
    handlers["GET", REPLIES] = delayed.append
    with page.expect_request(BASE + REPLIES):
        button(page, "답글 보기").first.press("Enter")
    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=[ROOT, new_root, {"id": 79, "content": "확인"}])
    field(page, "댓글").fill("확인")
    button(page, "댓글 등록").press("Enter")
    expect(shortcut).to_have_accessible_description("3개")
    delayed.pop().fulfill(json=[new_reply])
    expect(page.get_by_text("내 답글", exact=True)).to_have_count(0)
    expect(shortcut).to_have_accessible_description("3개")


def collapsed_reply(page, handlers):
    replies, sending = [], []
    handlers["GET", REPLIES] = lambda r: r.fulfill(json=replies)
    handlers["POST", REPLIES] = sending.append
    shortcut, _ = setup(page, handlers, [ROOT])
    button(page, "답글 보기").press("Enter")
    field(page, "답글").fill("새 답글")
    with page.expect_request(lambda r: r.method == "POST" and r.url == BASE + REPLIES):
        button(page, "답글 등록").press("Enter")
    button(page, "답글 닫기").press("Enter")
    replies.append({**REPLY, "content": "새 답글"})
    sending.pop().fulfill(json=replies[0])
    expect(shortcut).to_have_accessible_description("개수 미확인")
    button(page, "답글 보기").press("Enter")
    expect(shortcut).to_have_accessible_description("2개")


def removed_thread(page, handlers):
    pending = []
    handlers["GET", REPLIES] = lambda r: r.fulfill(json=[])
    handlers["POST", REPLIES] = pending.append
    shortcut, _ = setup(page, handlers, [ROOT])
    button(page, "답글 보기").press("Enter")
    field(page, "답글").fill("답글 작성 중")
    with page.expect_request(lambda r: r.method == "POST" and r.url == BASE + REPLIES):
        button(page, "답글 등록").press("Enter")
    new_root = {"id": 77, "content": "다른 댓글"}
    handlers["POST", COMMENTS] = lambda r: r.fulfill(json=new_root)
    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=[new_root])
    field(page, "댓글").fill(new_root["content"])
    button(page, "댓글 등록").press("Enter")
    expect(page.get_by_text(new_root["content"], exact=True)).to_be_visible()
    expect(field(page, "답글")).to_have_count(0)
    with page.expect_event("requestfinished", predicate=lambda req: req.method == "POST" and req.url == BASE + REPLIES):
        pending.pop().fulfill(json=REPLY)
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    expect(shortcut).to_have_accessible_description("1개")


def failed_read(page, handlers):
    handlers["GET", COMMENTS] = lambda r: r.fulfill(status=503, json={})
    login(page, "/community/6")
    shortcut = button(page, SHORTCUT)
    expect(shortcut).to_have_accessible_description("개수 미확인")
    shortcut.press("Enter")
    field(page, "댓글").fill("보관 중")
    handlers["GET", COMMENTS] = lambda r: r.fulfill(json=[ROOT])
    button(page, "다시 시도").press("Enter")
    expect(shortcut).to_have_accessible_description("1개")
    expect(field(page, "댓글")).to_have_value("보관 중")


def other_board(page, handlers):
    login(page, "/lost/3")
    expect(page.locator("article.article")).to_be_visible()
    expect(button(page, SHORTCUT)).to_have_count(0)


run(jump_and_submit, update_thread, read_order, collapsed_reply, removed_thread, failed_read, other_board)
