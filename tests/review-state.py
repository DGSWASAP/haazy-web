"""Opinion pagination and acknowledgements are checked before acting on them."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

REVIEWS = "/auth/admin/errand-reviews"
OPINIONS = "/api/errands/4/actions/41/opinions"


def other_page(page, handlers):
    case = {"title": "검토 대상", "errandId": 4, "actionId": 41,
            "kind": "COMPLETION", "cause": "TIMEOUT"}
    handlers["GET", REVIEWS] = lambda r: r.fulfill(json={
        "content": [case], "page": 0, "size": 20, "totalPages": 1, "totalElements": 1, "hasNext": False,
    })
    pages = []

    def load(route):
        number = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        pages.append(number)
        received = 0 if len(pages) == 2 else number
        route.fulfill(json={"page": received, "totalPages": 2,
                            "content": [{"id": received + 1, "content": f"검토 의견 {received + 1}"}]})

    handlers["GET", OPINIONS] = load
    login(page, "/admin/reviews")
    page.locator("main details summary").click()
    reason = field(page, "판정 사유")
    reason.fill("작성 중인 사유")
    button(page, "다음").press("Enter")
    expect(button(page, "다시 시도")).to_be_visible()
    expect(reason).to_be_disabled()
    expect(button(page, "판정 확정")).to_be_disabled()
    expect(page.get_by_text("검토 의견 1", exact=True)).to_have_count(0)
    button(page, "다시 시도").click()
    expect(page.get_by_text("검토 의견 2", exact=True)).to_be_visible()
    expect(reason).to_be_enabled()
    expect(reason).to_have_value("작성 중인 사유")
    assert pages == [0, 1, 1]


def opinion_receipt(page, handlers):
    path = "/api/errands/4/workflow"
    progress = {**DEMO[path]["json"], "workflowStatus": "UNDER_REVIEW",
                "currentAction": {"id": 41, "status": "ESCALATED"},
                "permissions": {"canSubmitOpinion": True}}
    handlers["GET", path] = lambda r: r.fulfill(json=progress)
    rows, sent = [], []

    def submit(route):
        sent.append(route.request.post_data_json)
        if len(sent) == 1:
            return route.fulfill(json={"id": 91, "content": "이전 의견"})
        rows.append({"id": 92, "content": sent[-1]["content"]})
        route.fulfill(json=rows[-1])

    handlers["GET", OPINIONS] = lambda r: r.fulfill(json={"content": rows, "page": 0, "totalPages": 1})
    handlers["POST", OPINIONS] = submit
    login(page, "/errands/4")
    draft = field(page, "검토 의견")
    draft.fill("작성한 의견")
    with page.expect_response(lambda r: r.url == BASE + OPINIONS and r.request.method == "POST"):
        button(page, "의견 제출").click()
    expect(page.get_by_role("alert")).to_be_visible()
    expect(draft).to_have_value("작성한 의견")
    button(page, "의견 제출").click()
    expect(draft).to_have_value("")
    expect(page.get_by_text("작성한 의견", exact=True)).to_be_visible()
    assert sent[0] == sent[1]


def resolution(page, handlers, outcome):
    case = {"title": "검토 기록", "errandId": 4, "actionId": 41,
            "kind": "COMPLETION", "cause": "TIMEOUT"}
    listing = {"content": [case], "page": 0, "size": 20, "totalPages": 1,
               "totalElements": 1, "hasNext": False}
    result = {"errandId": 4, "currentAction": {"id": 41}, "workflowStatus": "COMPLETED"}
    path = REVIEWS + "/41/resolve"
    paused = []
    handlers["GET", REVIEWS] = lambda r: r.fulfill(json=listing)
    handlers["GET", OPINIONS] = lambda r: r.fulfill(json={"page": 0, "totalPages": 0, "content": []})
    if outcome == "other":
        handlers["POST", path] = lambda r: r.fulfill(json={**result, "errandId": 5})
    elif outcome == "empty":
        handlers["POST", path] = lambda r: r.fulfill(status=204)
    else:
        handlers["POST", path] = lambda r: r.fulfill(status=503, json={})
    page.on("dialog", lambda d: d.accept())
    login(page, "/admin/reviews")
    page.locator("main details summary").click()
    page.get_by_role("combobox", name="판정", exact=True).select_option("COMPLETE")
    reason = field(page, "판정 사유")
    reason.fill("입력한 판정 사유")
    save = button(page, "판정 확정")
    handlers["GET", REVIEWS] = paused.append
    with page.expect_request(BASE + REVIEWS + "?*", timeout=5000):
        save.click()
    expect(page.locator("main > [role=status]")).to_contain_text("판정 결과를 확인하지 못했어요")
    expect(save).to_be_disabled()
    paused.pop().fulfill(status=503, json={})
    retry = button(page, "다시 시도")
    expect(retry).to_be_visible()
    expect(save).to_be_disabled()
    handlers["GET", REVIEWS] = lambda r: r.fulfill(json=listing)
    retry.click()
    expect(save).to_be_enabled()
    expect(reason).to_have_value("입력한 판정 사유")
    handlers["POST", path] = lambda r: r.fulfill(json=result)
    listing.update({"content": [], "totalElements": 0, "totalPages": 0})
    save.click()
    expect(page.locator("main > [role=status]")).to_contain_text("판정을 확정했어요.")
    expect(page.locator("main .article")).to_have_count(0)


def lost_resolution(page, handlers):
    resolution(page, handlers, "lost")


def different_errand(page, handlers):
    resolution(page, handlers, "other")


def missing_result(page, handlers):
    resolution(page, handlers, "empty")


run(opinion_receipt)
run(other_page, lost_resolution, different_errand, missing_result, admin=True)
