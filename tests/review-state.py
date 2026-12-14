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


run(opinion_receipt)
run(other_page, admin=True)
