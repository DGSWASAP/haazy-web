"""Profile refresh, independent guide reads and comment forms with local replies."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, field, login, run


def profile(page, handlers):
    login(page, "/me/edit")
    field(page, "닉네임").fill("변경한 합성 별명")
    result = {**DEMO[PROFILE]["json"], "nickname": "변경한 합성 별명", "grade": "BRONZE"}
    save, read = [], []
    handlers["PATCH", PROFILE] = save.append
    handlers["GET", PROFILE] = read.append
    with page.expect_request(lambda r: r.method == "PATCH"):
        button(page, "저장").click()
    page.locator(".topbar .bell").click()
    expect(page.locator("main h1")).to_have_text("알림함")
    with page.expect_request(BASE + PROFILE):
        save.pop().fulfill(json=result)
    expect(page.locator(".topbar")).to_be_visible()
    expect(page).to_have_url(BASE + "/inbox")
    read.pop().fulfill(json=result)
    expect(page.locator(".accountlink")).to_have_attribute("aria-label", "변경한 합성 별명 마이페이지")
    expect(page.locator("main h1")).to_have_text("알림함")
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=result)
    handlers["PATCH", PROFILE] = lambda r: r.fulfill(json=result)
    page.goto(BASE + "/me/edit")
    button(page, "저장").click()
    expect(page).to_have_url(BASE + "/me")
    expect(page.get_by_role("heading", name="변경한 합성 별명")).to_be_visible()


def profile_icon(page, handlers):
    profile = {**DEMO[PROFILE]["json"], "avatarId": "default"}
    handlers["GET", PROFILE] = lambda r: r.fulfill(json=profile)

    def save(route):
        profile["avatarId"] = route.request.post_data_json["avatarId"]
        route.fulfill(json=profile)

    handlers["PATCH", PROFILE] = save
    login(page, "/login")
    menu = ".dock" if page.viewport_size["width"] <= 900 else ".sidebar"
    def open_tab(path):
        page.locator(menu + f' a[href="{path}"]').first.click()

    for preset, symbol in [("heart", "♥"), ("default", "")]:
        open_tab("/me")
        page.get_by_role("link", name="프로필 수정").click()
        page.get_by_role("combobox", name="프로필 아이콘").select_option(preset)
        button(page, "저장").click()
        expect(page.locator(".profiletop .avatar")).to_have_text(symbol)
        open_tab("/")
        expect(page.locator(".accountlink .avatar")).to_have_text(symbol)
        if page.viewport_size["width"] > 700:
            expect(page.locator(".railprofile .avatar")).to_have_text(symbol)
        if not symbol:
            expect(page.locator(".accountlink img")).to_be_visible()


def long_nickname(page, handlers):
    nickname = "꿈" * 30
    bio = "점심시간에 도서관에서 함께 책을 읽고 이야기를 나눠요."
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={
        **DEMO[PROFILE]["json"], "nickname": nickname, "introduction": bio,
    })
    login(page, "/login")
    viewport = page.viewport_size
    if viewport["width"] > 700:
        avatar = page.locator(".railprofile .avatar").bounding_box()
        assert avatar["width"] == avatar["height"]
    for width in [601, 640]:
        page.set_viewport_size({"width": width, "height": 420})
        account = page.get_by_role("link", name=nickname + " 마이페이지")
        expect(account).to_be_in_viewport(ratio=1)
        expect(page.get_by_role("link", name="알림함 열기")).to_be_in_viewport(ratio=1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    account.press("Enter")
    expect(page.get_by_role("heading", name=nickname)).to_be_visible()
    page.set_viewport_size(viewport)
    expect(page.get_by_text(bio)).to_be_visible()
    avatar = page.locator(".profiletop .avatar").bounding_box()
    assert avatar["width"] == avatar["height"]
    edit = page.get_by_role("link", name="프로필 수정")
    assert edit.evaluate("""el => {
        const range = document.createRange();
        range.selectNodeContents(el);
        return range.getClientRects().length === 1;
    }""")
    edit.press("Enter")
    expect(field(page, "닉네임")).to_have_value(nickname)


def my_posts_profile(page, handlers):
    reads = []
    me = DEMO[PROFILE]["json"]["id"]

    def profile_read(route):
        reads.append(1)
        if len(reads) > 1:
            return route.fulfill(status=503, json={})
        route.fulfill(json=DEMO[PROFILE]["json"])

    posts = [dict(id=i, authorId=author, title=f"합성 게시글 {i}", content="내용")
             for i, author in enumerate([me, me + 1, me], 1)]
    handlers["GET", PROFILE] = profile_read
    handlers["GET", "/community/posts"] = lambda r: r.fulfill(json=posts)
    login(page, "/me")
    page.get_by_role("link", name="내 게시글").click()
    expect(page.locator(".postrow h3")).to_have_text(["합성 게시글 1", "합성 게시글 3"])
    expect(page.get_by_role("heading", level=2)).to_have_text("작성한 게시글 2개")
    assert len(reads) == 1


def my_activity(page, handlers):
    def applications(route):
        n = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        rows = [{"id": n + 1, "errandId": 5, "errandTitle": f"신청 내역 {n + 1}", "status": "APPLIED"}]
        route.fulfill(json={"content": rows, "page": n, "totalPages": 2, "hasNext": n == 0})

    handlers["GET", "/api/errands/me/applications"] = applications
    login(page, "/me")
    page.get_by_role("link", name="내 심부름").click()
    tab = button(page, "내 신청")
    tab.press("Enter")
    button(page, "다음").press("Enter")
    second = page.get_by_role("link", name="신청 내역 2")
    for browser_back in [True, False]:
        second.click()
        back = page.locator("main a.back")
        expect(back).to_be_visible()
        if browser_back:
            page.go_back()
        else:
            back.press("Enter")
        expect(page).to_have_url(BASE + "/me/errands")
        expect(tab).to_have_attribute("aria-pressed", "true")
        expect(second).to_be_visible()
    button(page, "요청한 심부름").click()
    tab.click()
    expect(page.get_by_role("link", name="신청 내역 1")).to_be_visible()
    page.goto(BASE + "/me/posts")
    page.locator(".postrow").first.click()
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/me/posts")


def ticket_receipts(page, handlers):
    for kind, name, first, details in [
        ("reports", "내 신고", 9223372036854775805,
         dict(targetType="COMMUNITY_POST", reason="반복해서 올라온 홍보", status="PENDING")),
        ("inquiries", "내 문의", 7,
         dict(title="기능 문의", content="신청 건 확인", status="OPEN")),
    ]:
        path = "/api/users/me/" + kind
        items = [dict(details, id=first + i, targetId=241 + i, createdAt="2026-12-13T02:30:00Z")
                 for i in range(2)]
        handlers["GET", path] = lambda r: r.fulfill(json={
            "content": items, "page": 0, "size": 20, "totalPages": 1, "totalElements": 2, "hasNext": False,
        })
        handlers["GET", path + "/" + str(first + 1)] = lambda r: r.fulfill(json=items[1])
        if kind == "reports":
            login(page, "/me")
        page.get_by_role("link", name=name).click()
        rows = page.locator("main a.row")
        expect(rows).to_have_count(2)
        expect(rows.first).to_contain_text(f"#{first}")
        expect(rows.last).to_contain_text(f"#{first + 1}")
        if kind == "reports":
            expect(rows.first).to_contain_text("게시글")
        rows.last.press("Enter")
        expect(page.locator("main .editor")).to_contain_text(f"#{first + 1}")
        expect(page.locator("main time")).to_have_attribute("datetime", items[1]["createdAt"])
        page.locator("main a.back").click()
        expect(rows.last).to_be_visible()
        page.locator("main a.back").click()


def inquiry_retry(page, handlers):
    path = "/api/users/me/inquiries"
    submitted = []

    def save(route):
        submitted.append(route.request.post_data_json)
        if len(submitted) == 1:
            return route.fulfill(status=503, json={})
        route.fulfill(json={**submitted[-1], "id": 42, "status": "OPEN"})

    handlers["POST", path] = save
    login(page, "/me/inquiries")
    page.get_by_role("link", name="문의 작성").click()
    field(page, "제목").fill("습득물 수령 방법")
    field(page, "문의 내용").fill("수령 장소를 알려주세요.")
    submit = button(page, "문의 접수")
    submit.click()
    expect(page.locator("main").get_by_role("alert")).to_be_in_viewport()
    assert submit.evaluate("""el => {
        const r = el.getBoundingClientRect();
        return el.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
    }""")
    submit.press("Enter")
    expect(page).to_have_url(BASE + "/me/inquiries")
    assert len(submitted) == 2 and submitted[0] == submitted[1]


def points_pages(page, handlers):
    def transactions(route):
        number = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        rows = [{"id": i, "description": f"합성 거래 {number * 20 + i}", "amount": 10}
                for i in range(1, 21)]
        route.fulfill(json={"number": number, "totalPages": 2, "content": rows})

    handlers["GET", "/api/points/me/transactions"] = transactions
    login(page, "/me/points")
    first = page.locator("main .panel > .row").first
    for name, index in [("다음", 21), ("이전", 1)]:
        button(page, name).press("Enter")
        expect(first.locator("strong")).to_have_text(f"합성 거래 {index}")
        expect(first).to_be_focused()
        expect(first).to_be_in_viewport()


def unblock_failure(page, handlers):
    path = "/api/users/me/blocks"
    name = "방과후배드민턴모임매니저"
    rows = [{"userId": i, "nickname": name} for i in (13, 14)]
    handlers["GET", path] = lambda r: r.fulfill(json={
        "content": rows, "page": 0, "size": 20, "totalPages": 1, "totalElements": 2, "hasNext": False,
    })
    handlers["DELETE", path + "/14"] = lambda r: r.fulfill(status=503, json={})
    confirmations = []
    page.on("dialog", lambda d: (confirmations.append(d.message), d.accept()))
    login(page, "/me")
    page.get_by_role("link", name="차단 관리").click()
    row = page.locator("main .row").last
    label = row.locator("strong")
    submit = button(row, "차단 해제")
    expect(label).to_be_visible()
    width = label.bounding_box()["width"]
    submit.click()
    error = row.get_by_role("alert")
    expect(error).to_be_in_viewport()
    assert label.bounding_box()["width"] >= width - 1
    assert error.bounding_box()["y"] >= submit.bounding_box()["y"] + submit.bounding_box()["height"]
    expect(submit).to_have_accessible_description(name + " · 회원 번호 14")
    assert name in confirmations[0] and "회원 번호 14" in confirmations[0]


def unblock_position(page, handlers):
    path = "/api/users/me/blocks"
    rows = [{"userId": i, "nickname": f"합성 회원 {i}"} for i in range(1, 21)]

    def listing(route):
        route.fulfill(json={"content": rows, "page": 0, "size": 20, "totalPages": 1,
                            "totalElements": len(rows), "hasNext": False})

    def remove(route):
        member = int(urlsplit(route.request.url).path.rsplit("/", 1)[-1])
        rows.remove({"userId": member, "nickname": f"합성 회원 {member}"})
        route.fulfill(status=204)

    handlers["GET", path] = listing
    handlers["DELETE", path + "/16"] = remove
    handlers["DELETE", path + "/20"] = remove
    page.on("dialog", lambda d: d.accept())
    login(page, "/me/blocks")
    for removed, active in [(16, 17), (20, 19)]:
        item = page.locator("main .row").filter(has=page.get_by_text(f"합성 회원 {removed}", exact=True))
        button(item, "차단 해제").focus()
        page.keyboard.press("Enter")
        target = page.locator("main .row").filter(has=page.get_by_text(f"합성 회원 {active}", exact=True))
        expect(target).to_be_focused()
        expect(target).to_be_in_viewport()
        page.keyboard.press("Tab")
        expect(button(target, "차단 해제")).to_be_focused()


def unblock_last_page(page, handlers):
    path = "/api/users/me/blocks"
    rows = [{"userId": i, "nickname": f"합성 회원 {i}"} for i in range(1, 22)]
    reads = []

    def listing(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        reads.append(index)
        route.fulfill(json={"content": rows[20 * index:20 * (index + 1)], "page": index, "size": 20,
                            "totalPages": (len(rows) + 19) // 20, "totalElements": len(rows),
                            "hasNext": len(rows) > 20 * (index + 1)})

    def unblock(route):
        removed = rows.pop()
        assert removed["userId"] == 21
        route.fulfill(status=204)

    handlers["GET", path] = listing
    handlers["DELETE", path + "/21"] = unblock
    page.on("dialog", lambda d: d.accept())
    login(page, "/me/blocks")
    button(page, "다음").press("Enter")
    expect(page.get_by_text("합성 회원 21", exact=True)).to_be_visible()
    button(page, "차단 해제").press("Enter")
    expect(button(page, "차단 해제")).to_have_count(20)
    expect(page.locator("main [data-page-item]").first).to_be_focused()
    expect(page.locator("main .pager")).to_have_count(0)
    assert reads == [0, 1, 1, 0]


def points_storage_failure(page, handlers):
    page.add_init_script("""const get = Storage.prototype.getItem, set = Storage.prototype.setItem;
      window.previewReadFails = window.previewWriteFails = true;
      Storage.prototype.getItem = function(key) {
        if (window.previewReadFails && key.startsWith('haazy.point-preview.')) throw new Error('fixture');
        return get.call(this, key);
      };
      Storage.prototype.setItem = function(key, value) {
        if (window.previewWriteFails && key.startsWith('haazy.point-preview.')) throw new Error('fixture');
        return set.call(this, key, value);
      };""")
    login(page, "/login")
    page.locator(".accountlink").click()
    page.get_by_role("link", name="12,400 포인트").click()
    expect(page.get_by_text("사용 가능", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="거래 내역")).to_be_visible()
    page.get_by_text("포인트 충전 체험", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("체험 포인트를 불러올 수 없어요")
    page.evaluate("window.previewReadFails = false")
    button(page, "다시 시도").click()
    field(page, "체험 포인트").fill("10")
    button(page, "체험 포인트 추가").click()
    expect(page.get_by_role("alert")).to_contain_text("저장하지 못했어요")
    page.evaluate("window.previewWriteFails = false")
    button(page, "체험 포인트 추가").click()
    expect(page.get_by_text("체험 포인트 10 P", exact=False)).to_be_visible()


def guides(page, handlers):
    public = "/api/info/public"
    member = "/api/info/member"
    doc = {"status": "UNCONFIGURED", "url": None}
    reads = []

    def docs(route):
        reads.append(1)
        route.fulfill(json={"terms": doc, "privacy": doc})

    handlers["GET", public] = docs
    handlers["GET", member] = lambda r: r.fulfill(status=503, json={})
    page.goto(BASE + "/guides")
    expect(page).to_have_title("이용 안내 · Haazy")
    expect(page.locator("main")).to_be_focused()
    expect(page.get_by_text("문서 준비 중")).to_have_count(2)
    back = page.locator('main a[href="/login"]')
    expect(back).to_have_count(1)
    page.keyboard.press("Tab")
    expect(back).to_be_focused()
    page.keyboard.press("Enter")
    expect(button(page, "로그인")).to_be_visible()
    login(page, "/")
    expect(page.locator(".homeview")).to_be_visible()
    page.goto(BASE + "/guides")
    expect(page.get_by_text("문서 준비 중")).to_have_count(2)
    handlers["GET", member] = lambda r: r.fulfill(json={"notices": doc})
    button(page, "다시 시도").click()
    expect(page.get_by_text("문서 준비 중")).to_have_count(3)
    assert len(reads) == 2
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/me")
    page.get_by_role("link", name="계정 설정").click()
    page.locator('main a[href="/guides"]').click()
    expect(page.get_by_text("문서 준비 중")).to_have_count(3)
    page.locator("main a.back").press("Enter")
    expect(page).to_have_url(BASE + "/settings")
    page.go_forward()
    expect(page).to_have_url(BASE + "/guides")


def comments(page, handlers):
    path = "/community/posts/6/comments"
    replies = path + "/3/replies"
    calls = []

    def post(route):
        calls.append(route.request.post_data_json["content"])
        if len(calls) == 1:
            return route.fulfill(status=503, json={})
        route.fulfill(json={})

    handlers["GET", path] = lambda r: r.fulfill(json=[{"id": 3, "content": "합성 댓글"}])
    handlers["GET", replies] = lambda r: r.fulfill(json=[])
    handlers["POST", path] = handlers["POST", replies] = post
    login(page, "/community/6")
    for label in ["댓글", "답글"]:
        if label == "답글":
            button(page, "답글 보기").click()
        text = field(page, label)
        save = button(page, label + " 등록")
        text.fill("   ")
        save.click()
        expect(page.get_by_text("내용을 입력해 주세요.")).to_be_visible()
        text.fill("  " + label + "  ")
        save.click()
        if label == "댓글":
            expect(save).to_be_enabled()
            expect(text).to_have_value("  댓글  ")
            save.click()
        expect(text).to_have_value("")
    assert calls == ["댓글", "댓글", "답글"]


def reply_draft(page, handlers):
    path = "/community/posts/6/comments"
    thread = path + "/3/replies"
    rows = [{"id": 3, "content": "기존 댓글"}]
    pending = []

    def add_comment(route):
        rows.append({"id": 4, "content": route.request.post_data_json["content"]})
        route.fulfill(json=rows[-1])

    handlers["GET", path] = lambda r: r.fulfill(json=rows)
    handlers["POST", path] = add_comment
    handlers["GET", thread] = lambda r: r.fulfill(json=[])
    handlers["POST", thread] = pending.append
    login(page, "/community/6")
    button(page, "답글 보기").press("Enter")
    reply = field(page, "답글")
    reply.fill("작성 중인 답글")
    button(page, "답글 닫기").press("Enter")
    expect(reply).to_be_hidden()
    button(page, "답글 보기").press("Enter")
    expect(reply).to_have_value("작성 중인 답글")
    field(page, "댓글").fill("새 댓글")
    button(page, "댓글 등록").click()
    expect(page.get_by_text("새 댓글", exact=True)).to_be_visible()
    expect(reply).to_have_value("작성 중인 답글")
    with page.expect_request(BASE + thread):
        button(page, "답글 등록").click()
    button(page, "답글 닫기").click()
    button(page, "답글 보기").first.click()
    expect(page.locator(".inset button[type=submit]")).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(button(page, "답글 등록")).to_be_enabled()
    expect(reply).to_have_value("작성 중인 답글")


def edit_reply(page, handlers):
    path = "/community/posts/6/comments"
    reply = {"id": 7, "authorId": DEMO[PROFILE]["json"]["id"], "content": "처음 답글", "parentId": 3}
    handlers["GET", path] = lambda r: r.fulfill(json=[{"id": 3, "content": "독서 모임"}])
    handlers["GET", path + "/3/replies"] = lambda r: r.fulfill(json=[reply])
    handlers["PATCH", path + "/7"] = lambda r: r.fulfill(status=503, json={})
    login(page, "/community/6")
    button(page, "답글 보기").press("Enter")
    item = page.locator(".comment .comment")
    item.locator("summary").press("Enter")
    edit = item.get_by_role("textbox")
    expect(edit).to_be_visible()
    assert edit.bounding_box()["width"] >= 180
    expect(edit).to_have_accessible_name("답글 내용")
    edit.fill("다시 쓴 답글")
    button(item, "저장").press("Enter")
    expect(item.get_by_role("alert")).to_be_visible()
    expect(edit).to_have_value("다시 쓴 답글")
    reply["content"] = "다시 쓴 답글"
    handlers["PATCH", path + "/7"] = lambda r: r.fulfill(json=reply)
    button(item, "저장").press("Enter")
    expect(item.get_by_text("다시 쓴 답글", exact=True)).to_be_visible()
    expect(item.get_by_role("alert")).to_have_count(0)


run(profile, profile_icon, long_nickname, my_posts_profile, my_activity, ticket_receipts, inquiry_retry, points_pages,
    unblock_failure, unblock_position, unblock_last_page, points_storage_failure, guides, comments, reply_draft, edit_reply)
