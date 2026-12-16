"""Run after npm run build:vercel. Only synthetic members and ticket data are used."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run


def ticket_status(page, handlers):
    login(page, "/admin")
    expect(page.locator("main h1")).to_have_text("운영 관리")
    for kind, status in [("inquiries", "OPEN"), ("inquiries", "CLOSED"),
                         ("reports", "DISMISSED"), ("reports", "RESOLVED"), ("reports", "PENDING")]:
        path = "/api/admin/" + kind + "/1"
        submitted, reads = [], []
        if kind == "reports":
            record = {"report": {"id": 1, "reason": "확인", "status": status,
                                 "targetId": 2, "targetType": "COMMUNITY_POST"}}
            detail = {"summary": record, "target": {"available": False}}
        else:
            record = detail = {"id": 1, "title": "문의", "content": "합성 문의", "status": status}

        def save(route):
            data = route.request.post_data_json
            submitted.append(data)
            if kind == "reports":
                record["report"]["status"] = data["status"]
                record["resolutionNote"] = data["resolutionNote"]
            else:
                record.update(data)
            route.fulfill(json=record)

        def load(route):
            reads.append(len(submitted))
            route.fulfill(json=detail)

        handlers["GET", path] = load
        handlers["PATCH", path] = save
        page.goto(BASE + "/admin/" + kind + "/1")
        select = page.get_by_role("combobox", name="처리 상태", exact=True)
        message = page.locator("textarea")
        if kind == "inquiries":
            select.select_option("ANSWERED")
            button(page, "처리 결과 저장").press("Enter")
            assert not submitted and not message.evaluate("e => e.validity.valid")
            message.fill("     ")
            button(page, "처리 결과 저장").click()
            expect(page.locator("main [role=alert]")).to_contain_text("답변")
            assert not submitted
            message.fill("")
            select.select_option(status)
        elif status != "PENDING":
            expect(page.get_by_text("처리 메모 없음")).to_be_visible()
            expect(button(page, "처리 결과 저장")).to_have_count(0)
            continue
        if status == "PENDING":
            expect(select).to_have_value("")
            button(page, "처리 결과 저장").click()
            assert not submitted and not select.evaluate("s => s.validity.valid")
            select.select_option("RESOLVED")
        # Inquiries check freshness before each save. Neither flow may
        # depend on an extra GET after a successful PATCH.
        assert reads == [0]
        if kind == "reports":
            handlers["GET", path] = lambda r: r.fulfill(status=503, json={})
        with page.expect_response(lambda r: r.request.method == "PATCH"):
            button(page, "처리 결과 저장").click()
        expect(page.get_by_text("처리 결과를 저장했어요.")).to_be_visible()
        assert len(submitted) == 1
        assert reads == ([0, 0] if kind == "inquiries" else [0])
        assert submitted[0]["status"] == ("RESOLVED" if status == "PENDING" else status)
        assert submitted[0]["resolutionNote" if kind == "reports" else "answer"] == ""
        if kind == "reports":
            expect(page.locator("main .tag")).to_have_text("해결")
            expect(button(page, "처리 결과 저장")).to_have_count(0)
        else:
            select.select_option("ANSWERED")
            message.fill("  처리한 답변  ")
            expect(page.get_by_text("처리 결과를 저장했어요.")).to_have_count(0)
            button(page, "처리 결과 저장").click()
            expect(page.get_by_text("답변 · 처리한 답변")).to_be_visible()
            expect(message).to_have_value("처리한 답변")
            assert reads == [0, 0, 1] and len(submitted) == 2


def processed_elsewhere(page, handlers):
    path = "/api/admin/reports/3"
    record = {"report": {"id": 3, "reason": "확인", "status": "PENDING",
                         "targetId": 2, "targetType": "COMMUNITY_POST"}}
    detail = {"summary": record, "target": {"available": False}}
    held = []
    handlers["GET", path] = lambda r: r.fulfill(json=detail)
    handlers["PATCH", path] = lambda r: r.fulfill(status=409, json={"code": "REPORT_ALREADY_PROCESSED"})
    login(page, "/admin/reports/3")
    page.get_by_role("combobox", name="처리 상태").select_option("RESOLVED")
    handlers["GET", path] = held.append
    submit = button(page, "처리 결과 저장")
    with page.expect_request(lambda r: r.method == "GET" and r.url == BASE + path):
        submit.click()
    expect(submit).to_have_count(0)
    held.pop().fulfill(status=503, json={})
    record["report"]["status"] = "DISMISSED"
    record["resolutionNote"] = "기존 처리 내용"
    handlers["GET", path] = lambda r: r.fulfill(json=detail)
    button(page, "다시 시도").click()
    expect(page.locator("main")).to_contain_text("기존 처리 내용")
    expect(submit).to_have_count(0)


def report_queue(page, handlers):
    path = "/api/admin/reports"
    last = {"report": {"id": 21, "reason": "마지막 신고", "status": "PENDING",
                       "targetId": 5, "targetType": "COMMUNITY_POST"}}
    calls = []

    def listing(route):
        query = parse_qs(urlsplit(route.request.url).query)
        index = int(query["page"][0])
        status = query.get("status", [""])[0]
        calls.append((index, status))
        total = 21 if last["report"]["status"] == "PENDING" else 20
        rows = [{"report": {**last["report"], "id": i, "reason": f"대기 {i}", "status": "PENDING"}}
                for i in range(1, 21)] if not index else ([last] if total > 20 else [])
        route.fulfill(json={"page": index, "size": 20, "totalPages": (total + 19) // 20,
                            "totalElements": total, "hasNext": not index and total > 20, "content": rows})

    def process(route):
        last["report"]["status"] = route.request.post_data_json["status"]
        route.fulfill(json=last)

    handlers["GET", path] = listing
    handlers["GET", path + "/21"] = lambda r: r.fulfill(json={"summary": last, "target": {"available": False}})
    handlers["PATCH", path + "/21"] = process
    login(page, "/admin")
    page.get_by_role("link", name="신고 처리").click()
    status = page.get_by_role("combobox", name="처리 상태")
    with page.expect_response(lambda r: "status=PENDING" in r.url):
        status.select_option("PENDING")
    button(page, "다음").click()
    row = page.get_by_role("link", name="마지막 신고")
    expect(row).to_be_focused()
    row.press("Enter")
    page.get_by_role("link", name="돌아가기").click()
    expect(row).to_be_visible()
    expect(status).to_have_value("PENDING")
    row.click()
    status.select_option("RESOLVED")
    button(page, "처리 결과 저장").click()
    expect(page.get_by_text("처리 결과를 저장했어요.")).to_be_visible()
    page.go_back()
    expect(page.get_by_role("link", name="대기 20")).to_be_visible()
    expect(status).to_have_value("PENDING")
    assert calls == [(0, ""), (0, "PENDING"), (1, "PENDING"), (1, "PENDING"),
                     (1, "PENDING"), (0, "PENDING")]


def member_selection(page, handlers):
    users = "/auth/admin/users"
    people = [dict(id=i, name=f"회원{i}", nickname=f"별명{i}", grade="BRONZE",
                   email=f"member{i}@example.invalid") for i in (1, 2)]
    first, second = [users + f"/member{i}%40example.invalid" for i in (1, 2)]
    held = []
    handlers["GET", users] = lambda r: r.fulfill(json=people)
    handlers["GET", first] = held.append
    handlers["GET", second] = lambda r: r.fulfill(json=people[1])
    login(page, "/admin/users")
    field(page, "이메일 검색어").fill("member")
    button(page, "회원 검색").click()
    choices = button(page, "회원 선택")
    expect(choices.first).to_have_accessible_description(people[0]["email"])
    expect(choices.last).to_have_accessible_description(people[1]["email"])
    name = page.locator(".inset input[name=name]")
    with page.expect_request(BASE + first):
        choices.first.click()
    choices.last.click()
    expect(name).to_have_value("회원2")
    expect(choices.last).to_have_attribute("aria-current", "true")
    held.pop().fulfill(json=people[0])
    expect(name).to_have_value("회원2")

    handlers["PATCH", second] = held.append
    handlers["GET", first] = lambda r: r.fulfill(json=people[0])
    name.fill("수정한 이름")
    with page.expect_request(lambda r: r.method == "PATCH"):
        button(page, "저장").click()
    expect(button(page, "회원 삭제")).to_be_disabled()
    expect(button(page, "포인트 충전")).to_be_disabled()
    choices.first.click()
    expect(name).to_have_value("회원1")
    held.pop().fulfill(json={**people[1], "name": "수정한 이름"})
    expect(page.get_by_text("수정한 이름", exact=True)).to_be_visible()
    expect(name).to_have_value("회원1")
    handlers["GET", users] = lambda r: r.fulfill(json=[])
    button(page, "회원 검색").click()
    expect(page.get_by_text("검색 결과가 없어요.")).to_be_visible()
    expect(button(page, "포인트 충전")).to_have_count(0)


def charge_recipient(page, handlers):
    path = "/auth/admin/users"
    people = [dict(id=i, name="학생", nickname="합성 회원", grade="BRONZE",
                   email=f"member{i}@example.invalid") for i in (1, 2)]
    handlers["GET", path] = lambda r: r.fulfill(json=people)
    for person in people:
        handlers["GET", path + f"/member{person['id']}%40example.invalid"] = lambda r, p=person: r.fulfill(json=p)
    dialogs, submitted = [], []

    def confirm(dialog):
        dialogs.append(dialog.message)
        if len(dialogs) <= 2:
            dialog.dismiss()
        else:
            dialog.accept()

    def charge(route):
        submitted.append(route.request.post_data_json)
        if len(submitted) == 1:
            return route.fulfill(status=503, json={})
        route.fulfill(status=204)

    handlers["POST", path + "/2/points"] = charge
    page.on("dialog", confirm)
    login(page, "/admin/users")
    field(page, "이메일 검색어").fill("member")
    button(page, "회원 검색").click()
    amount = field(page, "충전 포인트")
    submit = button(page, "포인트 충전")
    for i, person in enumerate(people):
        button(page, "회원 선택").nth(i).press("Enter")
        expect(page.locator(".inset")).to_contain_text(person["email"])
        amount.fill("120")
        submit.click()
        assert person["email"] in dialogs[i] and f"회원 ID {i+1}" in dialogs[i]
        expect(amount).to_have_value("120")
        assert not submitted
    submit.click()
    expect(page.locator(".inset [role=alert]")).to_be_visible()
    submit.click()
    expect(page.locator("button.toast")).to_contain_text("회원 ID 2")
    expect(amount).to_have_value("")
    assert len(submitted) == 2 and submitted[0] == submitted[1] and submitted[0]["amount"] == 120


def answer_confirmation(page, handlers):
    path = "/api/admin/inquiries/2"
    record = {"id": 2, "title": "합성 문의", "content": "내용", "status": "OPEN"}
    handlers["GET", path] = lambda r: r.fulfill(json=record)

    def mismatch(route):
        record.update(status="ANSWERED", answer="이전 답변")
        route.fulfill(json=record)

    handlers["PATCH", path] = mismatch
    login(page, "/admin/inquiries/2")
    page.get_by_role("combobox", name="처리 상태").select_option("ANSWERED")
    draft = page.locator("main textarea")
    draft.fill("새 답변")
    save = button(page, "처리 결과 저장")
    save.click()
    expect(page.get_by_text("답변 · 이전 답변", exact=True)).to_be_visible()
    expect(page.get_by_text("처리 결과를 저장했어요.")).to_have_count(0)
    expect(page.locator("main [role=alert]")).to_contain_text("답변")
    expect(draft).to_have_value("새 답변")
    handlers["PATCH", path] = lambda r: r.fulfill(json={**record, **r.request.post_data_json})
    save.click()
    expect(page.get_by_text("처리 결과를 저장했어요.")).to_be_visible()
    expect(page.get_by_text("답변 · 새 답변", exact=True)).to_be_visible()
    expect(page.locator("main [role=alert]")).to_have_count(0)


def note_confirmation(page, handlers):
    path = "/api/admin/reports/7"
    record = {"id": 7, "reason": "합성 신고", "status": "PENDING",
              "targetType": "COMMUNITY_POST", "targetId": 3}
    handlers["GET", path] = lambda r: r.fulfill(json={
        "summary": {"report": record}, "target": {"available": False},
    })
    handlers["PATCH", path] = lambda r: r.fulfill(json={
        "report": {**record, "status": "RESOLVED"}, "resolutionNote": None,
    })
    login(page, "/admin/reports/7")
    page.get_by_role("combobox", name="처리 상태").select_option("RESOLVED")
    page.locator("main textarea").fill("입력해 둔 메모")
    save = button(page, "처리 결과 저장")
    save.click()
    expect(page.locator("main .tag")).to_have_text("해결")
    expect(page.get_by_text("처리 결과를 저장했어요.")).to_have_count(0)
    expect(page.locator("main [role=alert]")).to_contain_text("입력해 둔 메모")
    expect(save).to_have_count(0)


run(ticket_status, processed_elsewhere, report_queue, member_selection, charge_recipient,
    answer_confirmation, note_confirmation, admin=True)
