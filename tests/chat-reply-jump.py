"""Reply links in the built room. All requests stay on the synthetic transport."""
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect
from isolated_web import BASE, DEMO, ROOT, button, field, login, run

ROOM = "/api/chat/rooms/5"
MESSAGES = ROOM + "/messages"
BIG = 9007199254740993
SAMPLE = DEMO[MESSAGES]["json"]
IMAGE = next((ROOT / "demo/media").glob("*.jpg"))


def row(n, text="같은 문장", **extra):
    return {**SAMPLE[1], "id": BIG+n, "content": text, **extra}


def quote(n, target, text="답장"):
    return row(n, f"↪ 「같은 문장」\n{text}", replyToMessageId=str(BIG+target))


def enter(page, handlers, rows, load=None):
    page.set_default_timeout(10000)
    cursors = []

    def history(route):
        query = parse_qs(urlsplit(route.request.url).query)
        if not query:
            return route.fulfill(json=rows)
        cursor = int(query["beforeId"][0])
        assert query == {"limit": ["100"], "beforeId": [str(cursor)]}
        cursors.append(cursor)
        load(route, cursor)

    handlers["GET", ROOM] = lambda r: r.fulfill(json={
        **DEMO[ROOM]["json"], "replyReferenceSupported": True, "albumSupported": True,
        "lastReadMessageId": rows[-1]["id"],
    })
    handlers["GET", MESSAGES] = history
    handlers["PUT", ROOM + "/read"] = lambda r: r.fulfill(status=204)
    login(page, "/chats/5")
    expect(page.locator(".statuspill")).to_have_text("실시간 연결")
    expect(page.locator(".bubble")).to_have_count(len(rows))
    return cursors


def bubble(page, n):
    return page.locator(f"#message-{BIG+n}")


def link(page, n):
    return bubble(page, n).get_by_role("button", name="원문으로 이동 · 같은 문장", exact=True)


def focused(page, n):
    target = bubble(page, n)
    expect(target).to_be_focused()
    expect(target).to_be_in_viewport()
    expect(target).to_have_attribute("data-reply-target", "")


def recent(page, handlers):
    rows = [row(1), row(2), *[row(i, f"중간 {i}") for i in range(3, 25)],
            quote(25, 1), quote(26, 2), row(27, "↪ 「같은 문장」\n이전 답장"),
            quote(28, 29), row(29, "↪ 「같은 문장」\n문자열", replyToMessageId="9223372036854775808")]
    cursors = enter(page, handlers, rows)
    expect(page.locator(".linked-quote")).to_have_count(2)
    expect(bubble(page, 27)).to_contain_text("원문 연결 없음")
    bubble(page, 25).click(position={"x": 14, "y": bubble(page, 25).bounding_box()["height"] - 8})
    expect(page.locator("[data-reply-target]")).to_have_count(0)
    link(page, 25).click(button="right")
    expect(page.get_by_role("menu")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("[data-reply-target]")).to_have_count(0)
    if page.viewport_size["width"] < 700:
        link(page, 25).tap()
    else:
        link(page, 25).click()
    focused(page, 1)
    search = field(page, "대화 내용 검색")
    search.fill("답장")
    expect(bubble(page, 2)).to_have_count(0)
    link(page, 26).press("Enter")
    focused(page, 2)
    expect(search).to_have_value("")
    expect(page.locator("[data-reply-target]")).to_have_count(0)
    assert not cursors
    page.reload()
    link(page, 26).press("Space")
    focused(page, 2)


def older(page, handlers):
    old = [row(i) for i in range(1, 101)]
    recent = [row(201, "지금"), quote(202, 100)]
    cursors = enter(page, handlers, recent, lambda r, _: r.fulfill(json=old))
    editor = field(page, "메시지")
    editor.fill("작성 중")
    page.locator(".composer input[type=file]").set_input_files(IMAGE)
    expect(page.locator(".attachment img")).to_have_count(1)
    link(page, 202).press("Enter")
    focused(page, 100)
    assert cursors == [BIG+101]
    expect(button(page, "더 이전 대화")).to_be_visible()
    expect(editor).to_have_value("작성 중")
    expect(page.locator(".attachment img")).to_have_count(1)
    button(page, "최근 대화로 돌아가기").click()
    expect(link(page, 202)).to_be_visible()
    expect(editor).to_have_value("작성 중")


def unavailable(page, handlers):
    deleted = row(1, "삭제된 메시지", contentDeletedAt="2026-12-16T10:00:00", revision=1)
    rows = [deleted, quote(40, 1), quote(41, 10)]
    attempts = [{"json": [row(9)]}, {"status": 403, "json": {}},
                {"status": 503, "json": {}}, {"json": [{**deleted, "id": BIG+10}]}, {"json": [row(10)]}]
    cursors = enter(page, handlers, rows, lambda route, _: route.fulfill(**attempts.pop(0)))
    link(page, 40).press("Enter")
    expect(page.locator(".reply-jump")).to_contain_text("삭제된 원문")
    assert not cursors
    for message in ("볼 수 없어요", "볼 수 없어요", "다시 눌러", "삭제된 원문"):
        with page.expect_response(lambda r: "beforeId=" in r.url):
            link(page, 41).press("Enter")
        expect(page.locator(".reply-jump")).to_contain_text(message)
        expect(page.locator("[data-reply-target]")).to_have_count(0)
        expect(bubble(page, 9)).to_have_count(0)
    link(page, 41).press("Enter")
    focused(page, 10)
    assert not attempts and cursors == [BIG+11]*5


def cancel_and_leave(page, handlers):
    listing = DEMO["/api/chat/rooms/my/page?page=0&size=20"]["json"]
    other = {**DEMO[ROOM]["json"], "id": 6, "name": "다른 방"}
    handlers["GET", "/api/chat/rooms/my/page"] = lambda r: r.fulfill(json={
        **listing, "content": [DEMO[ROOM]["json"], other], "totalElements": 2,
    })
    handlers["GET", "/api/chat/rooms/6"] = lambda r: r.fulfill(json=other)
    handlers["GET", "/api/chat/rooms/6/messages"] = lambda r: r.fulfill(json=[])
    pending = []
    cursors = enter(page, handlers, [row(30), quote(31, 1), quote(32, 30)], lambda r, _: pending.append(r))
    for action in ("Escape", "cancel", "other", "leave"):
        with page.expect_request(lambda r: "beforeId=" in r.url):
            link(page, 31).press("Enter")
        expect(page.locator(".reply-jump")).to_contain_text("찾고 있어요")
        link(page, 31).press("Enter")
        assert len(pending) == 1
        with page.expect_event("requestfailed", predicate=lambda r: "beforeId=" in r.url):
            if action == "Escape":
                page.keyboard.press("Escape")
                expect(link(page, 31)).to_be_focused()
            elif action == "cancel":
                button(page.locator(".reply-jump"), "취소").click()
            elif action == "other":
                link(page, 32).press("Enter")
                focused(page, 30)
            elif page.viewport_size["width"] < 700:
                page.locator("main a.back").click()
            else:
                page.locator('.roomrow[href="/chats/6"]').click()
        pending.pop().abort()
        expect(bubble(page, 1)).to_have_count(0)
        expect(page.locator(".reply-jump")).to_have_count(0)
    if page.viewport_size["width"] < 700:
        page.locator('.roomrow[href="/chats/6"]').click()
    expect(page).to_have_url(BASE + "/chats/6")
    expect(page.get_by_text("첫 메시지를 보내보세요.")).to_be_visible()
    assert cursors == [BIG+2]*4

def send_and_reload(page, handlers):
    rows, sent = [row(1), row(2)], []

    def lookup(route):
        target = parse_qs(urlsplit(route.request.url).query)["ids"][0]
        route.fulfill(json=[m for m in rows if str(m["id"]) == target])

    def deliver(route):
        body = route.request.post_data_json
        sent.append(body)
        if len(sent) == 1:
            return route.fulfill(status=503, json={})
        rows.append({**SAMPLE[2], **body, "id": BIG+3})
        route.fulfill(json=rows[-1])

    handlers["GET", MESSAGES + "/lookup"] = lookup
    handlers["POST", MESSAGES] = deliver
    enter(page, handlers, rows)
    text = field(page, "메시지")
    for i in (1, 2):
        bubble(page, i).click(button="right")
        page.get_by_role("menuitem", name="답장하기").click()
        text.fill("같은 답장")
        text.press("Enter")
        if i == 1:
            expect(page.locator(".composer [role=alert]")).to_be_visible()
            expect(text).to_have_value("같은 답장")
    expect(link(page, 3)).to_be_visible()
    assert [m["replyToMessageId"] for m in sent] == [str(BIG+1), str(BIG+2)]
    assert sent[0]["requestId"] != sent[1]["requestId"]
    assert sent[0]["content"] == sent[1]["content"] == "↪ 「같은 문장」\n같은 답장"
    page.reload()
    link(page, 3).press("Enter")
    focused(page, 2)


def removed_in_flight(page, handlers):
    rows, pending = [quote(20, 1)], []
    enter(page, handlers, rows, lambda r, _: pending.append(r))
    with page.expect_request(lambda r: "beforeId=" in r.url):
        link(page, 20).press("Enter")
    rows[0] = row(20, "삭제된 메시지", contentDeletedAt="2026-12-16T10:00:00", revision=1)
    with page.expect_event("requestfailed", predicate=lambda r: "beforeId=" in r.url):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    pending[0].abort()
    expect(bubble(page, 20)).to_have_text("삭제된 메시지")
    expect(page.locator(".linked-quote, [data-reply-target]")).to_have_count(0)


run(recent, older, unavailable, cancel_and_leave, send_and_reload, removed_in_flight)
