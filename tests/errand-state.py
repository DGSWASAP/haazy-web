"""Synthetic applicant selection and review loading, without a live service."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

ERRAND = "/api/errands/5"
APPLICATIONS = ERRAND + "/applications"
REVIEWS = "/auth/admin/errand-reviews"


def page_data(rows):
    return {"content": rows, "page": 0, "size": 20, "totalPages": 1, "totalElements": len(rows), "hasNext": False}


def selection(page, handlers):
    rows = [{"id": i + 1, "errandId": 5, "status": "APPLIED", "applicantNickname": "합성 " + str(i + 1)}
            for i in range(2)]
    handlers["GET", APPLICATIONS] = lambda r: r.fulfill(json=page_data(rows))
    selected = APPLICATIONS + "/1/select"
    pending = []
    handlers["POST", selected] = pending.append
    login(page, "/errands/5")
    page.on("dialog", lambda d: d.accept())
    choose = button(page, "선정")
    random = button(page, "랜덤 매칭")
    handlers["DELETE", ERRAND] = pending.append
    remove = button(page, "삭제")
    expect(choose.first).to_be_enabled()
    with page.expect_request(lambda r: r.method == "DELETE"):
        remove.click()
    expect(choose.first).to_be_disabled()
    pending.pop().fulfill(status=503, json={})
    expect(choose.first).to_be_enabled()
    page.get_by_text("취소 요청", exact=True).click()
    cancel = button(page, "취소 요청 보내기")
    expect(cancel).to_be_enabled()
    with page.expect_request(BASE + selected):
        choose.first.click()
    expect(choose.last).to_be_disabled()
    expect(random).to_be_disabled()
    expect(cancel).to_be_disabled()
    expect(remove).to_be_disabled()
    expect(page.get_by_role("link", name="수정", exact=True)).to_have_count(0)
    pending.pop().fulfill(status=503, json={})
    expect(button(page, "최신 상태 확인")).to_be_visible()
    expect(choose.last).to_be_disabled()
    rows[0]["status"] = "WITHDRAWN"
    button(page, "최신 상태 확인").click()
    expect(choose).to_have_count(1)
    expect(choose).to_be_enabled()
    handlers["POST", ERRAND + "/random-match"] = pending.append
    with page.expect_request(BASE + ERRAND + "/random-match"):
        random.click()
    expect(choose).to_be_disabled()
    handlers["GET", ERRAND] = lambda r: r.fulfill(json={**DEMO[ERRAND]["json"], "status": "MATCHED"})
    handlers["GET", ERRAND + "/workflow"] = lambda r: r.fulfill(json={"errandId": 5, "workflowStatus": "IN_PROGRESS"})
    pending.pop().fulfill(json={"errandId": 5, "status": "MATCHED", "performerId": 2,
                                "workflowStatus": "IN_PROGRESS", "newlyMatched": True, "nickname": "합성"})
    expect(choose).to_have_count(0)
    expect(page.get_by_role("heading", name="진행중", exact=True)).to_be_visible()


def selection_recovery(page, handlers):
    rows = [{"id": i, "errandId": 5, "status": "APPLIED", "applicantNickname": f"지원자 {i}"}
            for i in range(1, 21)]
    handlers["GET", APPLICATIONS] = lambda r: r.fulfill(json=page_data(rows))
    handlers["POST", APPLICATIONS + "/1/select"] = lambda r: r.fulfill(status=503, json={})
    login(page, "/errands/5")
    page.once("dialog", lambda d: d.accept())
    choose = button(page, "선정")
    choose.first.press("Enter")
    refresh = button(page, "최신 상태 확인")
    expect(refresh).to_be_visible()
    expect(refresh).to_be_in_viewport(ratio=1)
    expect(refresh).to_be_focused()
    expect(choose.first).to_be_disabled()
    rows[0]["status"] = "WITHDRAWN"
    refresh.press("Enter")
    expect(choose).to_have_count(19)
    progress = page.get_by_role("heading", name="심부름 진행")
    expect(progress).to_be_focused()
    expect(progress).to_be_in_viewport(ratio=1)
    page.keyboard.press("Tab")
    expect(choose.first).to_be_focused()
    pending = []
    handlers["POST", APPLICATIONS + "/2/select"] = pending.append
    page.once("dialog", lambda d: d.accept())
    with page.expect_request(BASE + APPLICATIONS + "/2/select"):
        choose.first.press("Enter")
    share = button(page, "공유")
    share.focus()
    pending.pop().fulfill(status=503, json={})
    expect(refresh).to_be_visible()
    expect(share).to_be_focused()


def applicant_names(page, handlers):
    name = "도서부에서 책 읽는 다온"
    rows = [{"id": i, "errandId": 5, "status": "APPLIED", "applicantNickname": name,
             "message": "수업이 끝나면 연락드릴게요. " * 6 if i == 1 else ""} for i in [1, 2]]
    handlers["GET", APPLICATIONS] = lambda r: r.fulfill(json=page_data(rows))
    login(page, "/errands/5")
    choices = button(page, "선정")
    expect(choices).to_have_count(2)
    row = page.locator("main fieldset .row").first
    message = row.locator("span").last.bounding_box()
    control = choices.first.bounding_box()
    assert message["y"] >= control["y"] + control["height"]
    assert message["width"] > row.bounding_box()["width"] * 0.75
    labels = [name + " · 신청 번호 " + str(i) for i in (1, 2)]
    for choice, label in zip(choices.all(), labels):
        expect(choice).to_have_accessible_description(label)
        confirmations = []
        page.once("dialog", lambda dialog: (confirmations.append(dialog.message), dialog.dismiss()))
        choice.press("Enter")
        assert label in confirmations[0]
    expect(choices.first).to_be_enabled()


def workflow_page(route):
    url = urlsplit(route.request.url)
    params = parse_qs(url.query)
    n, size = int(params["page"][0]), int(params["size"][0])
    rows = []
    for i in range(n * size + 1, (n + 1) * size + 1):
        if url.path == APPLICATIONS:
            rows.append({"id": i, "errandId": 5, "status": "APPLIED", "applicantNickname": f"지원자 {i}"})
        else:
            rows.append({"id": i, "content": f"검토 의견 {i}"})
    route.fulfill(json={"content": rows, "page": n, "size": size,
                        "totalPages": 2, "totalElements": 2 * size, "hasNext": n == 0})


def applicant_pages(page, handlers):
    handlers["GET", APPLICATIONS] = workflow_page
    login(page, "/errands/5")
    button(page, "다음").click()
    expect(page.get_by_text("지원자 21", exact=True)).to_be_in_viewport(ratio=1)
    expect(page.get_by_role("heading", name="신청자", exact=True)).to_be_focused()
    button(page, "이전").press("Enter")
    expect(page.get_by_text("지원자 1", exact=True)).to_be_in_viewport(ratio=1)


def opinion_pages(page, handlers):
    path = "/api/errands/4"
    handlers["GET", path + "/workflow"] = lambda r: r.fulfill(json={
        "errandId": 4, "workflowStatus": "UNDER_REVIEW", "permissions": {"canSubmitOpinion": True},
        "currentAction": {"id": 21, "kind": "COMPLETION", "status": "ESCALATED"},
    })
    handlers["GET", path + "/actions/21/opinions"] = workflow_page
    login(page, "/errands/4")
    draft = field(page, "검토 의견")
    draft.fill("작성 중인 의견")
    button(page, "다음").click()
    expect(page.get_by_text("검토 의견 51", exact=True)).to_be_in_viewport(ratio=1)
    expect(draft).to_have_value("작성 중인 의견")


def respond(page, handlers):
    path = "/api/errands/4"
    action = {
        "id": 24, "kind": "CANCELLATION", "status": "PENDING", "initiatorId": 102,
        "reason": "수업 일정이 바뀌었습니다.", "deadlineAt": "2026-12-15T03:30:00Z",
    }
    workflow = {
        **DEMO[path + "/workflow"]["json"],
        "workflowStatus": "CANCELLATION_PENDING",
        "currentAction": action,
        "permissions": {"canRespond": True},
    }
    handlers["GET", path + "/workflow"] = lambda r: r.fulfill(json=workflow)
    pending = []
    endpoint = path + "/actions/24/respond"
    handlers["POST", endpoint] = pending.append
    login(page, "/errands/4")
    decision = page.get_by_role("combobox", name="결정", exact=True)
    reason = field(page, "이견 사유")
    submit = button(page, "응답 보내기")
    expect(page.get_by_text(action["reason"], exact=False)).to_be_visible()
    expect(page.get_by_text("운영자 검토 요청", exact=True)).to_be_visible()
    expect(page.locator("main time")).to_have_attribute("datetime", action["deadlineAt"])
    expect(decision).to_have_value("")
    expect(reason).to_be_hidden()
    submit.click()
    expect(decision).to_be_focused()
    decision.select_option("DISAGREE")
    submit.click()
    expect(reason).to_be_focused()
    assert not pending
    page.get_by_text("운영자 검토 요청", exact=True).click()
    review = button(page, "검토 요청")
    expect(review).to_be_enabled()
    reason.fill("취소에 동의하지 않습니다")
    with page.expect_request(BASE + endpoint):
        submit.click()
    rejected = pending.pop()
    expect(review).to_be_disabled()
    assert rejected.request.post_data_json == {"decision": "DISAGREE", "reason": "취소에 동의하지 않습니다"}
    rejected.fulfill(status=400, json={})
    expect(submit).to_be_enabled()
    expect(review).to_be_enabled()
    decision.select_option("AGREE")
    expect(reason).to_be_hidden()
    with page.expect_request(BASE + endpoint):
        submit.click()
    accepted = pending.pop()
    assert accepted.request.post_data_json == {"decision": "AGREE"}
    workflow.update(workflowStatus="CANCELLED", currentAction=None, permissions={})
    accepted.fulfill(json=workflow)
    expect(page.get_by_role("heading", name="취소됨", exact=True)).to_be_visible()
    expect(page.locator("main time")).to_have_count(0)


def changed_while_responding(page, handlers):
    path = "/api/errands/4"
    workflow = {
        "errandId": 4, "workflowStatus": "COMPLETION_PENDING",
        "currentAction": {"id": 21, "kind": "COMPLETION", "status": "PENDING"},
        "permissions": {"canRespond": True},
    }
    handlers["GET", path + "/workflow"] = lambda r: r.fulfill(json=workflow)
    submissions = []

    def in_review(route):
        submissions.append(1)
        workflow.update(workflowStatus="UNDER_REVIEW", permissions={"canSubmitOpinion": True})
        workflow["currentAction"]["status"] = "ESCALATED"
        route.fulfill(status=409, json={"code": "ERRAND_REVIEW_REQUIRED", "message": "검토 중입니다."})

    handlers["POST", path + "/actions/21/respond"] = in_review
    handlers["GET", path + "/actions/21/opinions"] = lambda r: r.fulfill(json=page_data([]))
    login(page, "/errands/4")
    page.get_by_role("combobox", name="결정").select_option("AGREE")
    button(page, "응답 보내기").click()
    expect(page.get_by_role("alert")).to_contain_text("검토 중입니다.")
    expect(button(page, "응답 보내기")).to_be_disabled()
    expect(button(page, "최신 상태 확인")).to_be_focused()
    button(page, "최신 상태 확인").press("Enter")
    expect(button(page, "의견 제출")).to_be_enabled()
    expect(button(page, "응답 보내기")).to_have_count(0)
    assert len(submissions) == 1


def observer(page, handlers):
    path = "/api/errands/4"
    parties = {"requesterId": 102, "performerId": 103}
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], **parties})
    handlers["GET", path + "/workflow"] = lambda r: r.fulfill(json={
        **parties, "errandId": 4, "workflowStatus": "COMPLETION_PENDING",
        "currentAction": {"id": 24, "kind": "COMPLETION", "status": "PENDING", "initiatorId": 103},
    })
    login(page, "/errands/4")
    expect(page.get_by_role("heading", name="완료 확인중", exact=True)).to_be_visible()
    expect(page.get_by_text("운영자 검토 요청", exact=True)).to_have_count(0)
    expect(button(page, "응답 보내기")).to_have_count(0)


def reviews(page, handlers):
    first_id = 9223372036854775806
    cases = [{"title": "검토 " + str(i), "errandId": i, "actionId": 100 + i,
              "requesterId": first_id, "performerId": first_id - 1,
              "cause": "TIMEOUT", "kind": "COMPLETION"} for i in range(1, 21)]
    me = DEMO["/api/users/me"]["json"]["id"]
    cases[1]["requesterId"] = me
    cases[2]["performerId"] = str(me)
    handlers["GET", REVIEWS] = lambda r: r.fulfill(json=page_data(cases))
    reads, sent = [], []

    def opinions(route):
        reads.append(route.request.url)
        if len(reads) == 1:
            return route.fulfill(status=503, json={})
        route.fulfill(json={"content": [
            {"id": 1, "authorId": first_id, "content": "첫 의견"},
            {"id": 2, "authorId": first_id - 1, "content": "다음 의견"},
            {"id": 3, "content": "익명 의견"},
        ], "totalPages": 1, "page": 0})

    def resolve(route):
        sent.append(route.request.post_data_json)
        cases.pop(0)
        route.fulfill(json={"errandId": 1, "currentAction": {"id": 101}, "workflowStatus": "CANCELLED"})

    handlers["GET", "/api/errands/1/actions/101/opinions"] = opinions
    for i in [2, 3]:
        handlers["GET", f"/api/errands/{i}/actions/{100+i}/opinions"] = opinions
    handlers["POST", REVIEWS + "/101/resolve"] = resolve
    login(page, "/admin/reviews")
    items = page.locator("main details summary")
    expect(items).to_have_count(20)
    assert not reads
    items.first.click()
    decision = page.get_by_role("combobox", name="판정", exact=True)
    expect(button(page, "다시 시도")).to_be_visible()
    expect(decision).to_be_disabled()
    button(page, "다시 시도").click()
    expect(page.get_by_text("요청자 · 첫 의견")).to_be_visible()
    expect(page.get_by_text("수행자 · 다음 의견")).to_be_visible()
    expect(page.get_by_text("작성자 미확인 · 익명 의견")).to_be_visible()
    expect(decision).to_have_value("")
    decision.select_option("CANCEL")
    field(page, "판정 사유").fill("합성 판정")
    items.first.click()
    items.first.click()
    expect(field(page, "판정 사유")).to_have_value("합성 판정")
    assert len(reads) == 2
    confirmations = []
    page.on("dialog", lambda d: (confirmations.append(d.message), d.accept()))
    button(page, "판정 확정").click()
    assert all(s in confirmations[0] for s in ("검토 1", "완료 요청", "‘취소’ 판정"))
    expect(items).to_have_count(19)
    assert sent == [{"decision": "CANCEL", "reason": "합성 판정"}]
    for i in [0, 1]:
        case = page.locator("main .article").nth(i)
        expect(case).to_contain_text("다른 운영자가 판정")
        case.locator("summary").click()
        expect(case.get_by_text("첫 의견", exact=True)).to_be_visible()
        expect(button(case, "판정 확정")).to_have_count(0)


def review_queue(page, handlers):
    cases = [{"title": f"검토 {i}", "errandId": i, "actionId": 100 + i,
              "cause": "DISAGREEMENT", "kind": "CANCELLATION"} for i in (1, 2)]
    handlers["GET", REVIEWS] = lambda r: r.fulfill(json=page_data(cases))
    for i in (1, 2):
        handlers["GET", f"/api/errands/{i}/actions/{100+i}/opinions"] = lambda r: r.fulfill(
            json={"content": [], "totalPages": 0, "page": 0})
    handlers["POST", REVIEWS + "/101/resolve"] = lambda r: r.fulfill(
        json={"errandId": 1, "currentAction": {"id": 101}, "workflowStatus": "CANCELLED"})
    handlers["POST", REVIEWS + "/102/resolve"] = lambda r: r.fulfill(
        status=409, json={"code": "ERRAND_STATE_CONFLICT"})
    page.on("dialog", lambda d: d.accept())
    login(page, "/admin/reviews")
    rows = page.locator("main .article")
    first = rows.filter(has_text="검토 1")
    second = rows.filter(has_text="검토 2")
    for row in [first, second]:
        row.locator("summary").click()
        row.locator("select").select_option("CANCEL")
        row.locator("textarea").fill("작성 중인 판정 사유")
    handlers["GET", REVIEWS] = lambda r: r.fulfill(status=503, json={})
    button(first, "판정 확정").click()
    expect(button(page, "다시 시도")).to_be_visible()
    expect(button(first, "판정 확정")).to_have_count(0)
    expect(second.locator("textarea")).to_have_value("작성 중인 판정 사유")
    cases.pop(0)
    handlers["GET", REVIEWS] = lambda r: r.fulfill(json=page_data(cases))
    button(page, "다시 시도").click()
    expect(rows).to_have_count(1)
    expect(second.locator("select")).to_have_value("CANCEL")
    expect(second.locator("textarea")).to_have_value("작성 중인 판정 사유")
    cases.clear()
    button(second, "판정 확정").click()
    expect(page.locator("main [role=status]")).to_contain_text("검토 상태가 바뀌어")
    expect(rows).to_have_count(0)


def last_review_page(page, handlers):
    cases = [{"title": f"검토 사례 {i}", "errandId": i, "actionId": 100 + i,
              "cause": "TIMEOUT", "kind": "COMPLETION"} for i in range(1, 22)]
    reads, writes = [], []

    def listing(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        reads.append(index)
        if len(reads) == 4:
            return route.fulfill(status=503, json={})
        route.fulfill(json={"content": cases[index * 20:(index + 1) * 20], "page": index, "size": 20,
                            "totalPages": (len(cases) + 19) // 20, "totalElements": len(cases),
                            "hasNext": len(cases) > (index + 1) * 20})

    def resolve(route):
        writes.append(cases.pop()["actionId"])
        route.fulfill(json={"errandId": 21, "currentAction": {"id": 121}, "workflowStatus": "CANCELLED"})

    handlers["GET", REVIEWS] = listing
    handlers["GET", "/api/errands/21/actions/121/opinions"] = lambda r: r.fulfill(
        json={"content": [], "totalPages": 0, "page": 0})
    handlers["POST", REVIEWS + "/121/resolve"] = resolve
    page.on("dialog", lambda d: d.accept())
    login(page, "/admin/reviews")
    button(page, "다음").press("Enter")
    expect(page.get_by_role("link", name="검토 사례 21")).to_be_focused()
    page.locator("main summary").click()
    page.locator("main select").select_option("CANCEL")
    field(page, "판정 사유").fill("확인한 사유")
    button(page, "판정 확정").press("Enter")
    button(page, "다시 시도").press("Enter")
    expect(page.locator("main .article")).to_have_count(20)
    expect(page.locator("main .article a").first).to_be_focused()
    expect(page.locator("main .pager")).to_have_count(0)
    assert reads == [0, 1, 1, 0, 0] and writes == [121]


run(selection, selection_recovery, applicant_names, applicant_pages, opinion_pages, respond, changed_while_responding)
run(observer, reviews, review_queue, last_review_page, admin=True)
