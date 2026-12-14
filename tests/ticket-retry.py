"""A retry key follows the submitted fields, including after a whitespace edit."""
from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run


def submit_ticket(page, handlers, *, report):
    kind = "reports" if report else "inquiries"
    path = f"/api/users/me/{kind}"
    receipts = []

    def respond(route):
        receipts.append(route.request.post_data_json)
        if len(receipts) <= 3:
            return route.fulfill(status=503, json={"message": f"처리 결과 확인 필요 {len(receipts)}"})
        route.fulfill(json={**receipts[-1], "id": 52, "status": "PENDING" if report else "OPEN"})

    handlers["POST", path] = respond
    login(page, "/me")
    page.get_by_role("link", name="내 신고" if report else "내 문의", exact=True).click()
    page.get_by_role("link", name="신고하기" if report else "문의 작성", exact=True).click()
    if report:
        field(page, "대상 번호").fill("11")
    else:
        field(page, "제목").fill("  문의 제목 ")
    draft = page.get_by_role("textbox", name="신고 사유" if report else "문의 내용", exact=True)
    submit = button(page, "신고 접수" if report else "문의 접수")
    for i, text in enumerate(["확인 부탁드립니다.  ", "확인 부탁드립니다.", "다른 내용", " 확인 부탁드립니다."], 1):
        if not report and i == 2:
            field(page, "제목").fill("문의 제목")
        draft.fill(text)
        with page.expect_request(lambda req: req.method == "POST" and req.url == BASE + path):
            submit.press("Enter")
        if i <= 3:
            expect(page.get_by_role("alert")).to_have_text(f"처리 결과 확인 필요 {i}")
    expect(page).to_have_url(BASE + "/me/" + kind)
    assert len(receipts) == 4
    ids = [receipt.pop("requestId") for receipt in receipts]
    assert receipts[0] == receipts[1] == receipts[3] != receipts[2]
    assert ids[0] == ids[1] == ids[3] != ids[2]


def inquiry(page, handlers):
    submit_ticket(page, handlers, report=False)


def report(page, handlers):
    submit_ticket(page, handlers, report=True)


run(inquiry, report)
