"""Retry keys represent the operation and the normalized fields on the wire."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run


def retries(page, handlers, path, label, submit):
    attempts = []

    def respond(route):
        attempts.append(route.request.post_data_json)
        route.fulfill(status=503, json={"message": f"재시도 안내 {len(attempts)}"})

    handlers["POST", path] = respond
    for i, text in enumerate(["  다시 확인 ", "다시 확인", "다른 내용", " 다시 확인"], 1):
        field(page, label).fill(text)
        with page.expect_request(BASE + path):
            button(page, submit).press("Enter")
        expect(page.get_by_role("alert")).to_have_text(f"재시도 안내 {i}")
    ids = [attempt.pop("requestId") for attempt in attempts]
    assert attempts[0] == attempts[1] == attempts[3] != attempts[2]
    assert ids[0] == ids[1] == ids[3] != ids[2]


def apply(page, handlers):
    login(page, "/errands/1")
    retries(page, handlers, "/api/errands/1/applications", "신청 메시지 (선택)", "도움 신청")


def cancel(page, handlers):
    login(page, "/errands/4")
    page.get_by_text("취소 요청", exact=True).click()
    retries(page, handlers, "/api/errands/4/cancellation-requests", "취소 사유", "취소 요청 보내기")


def opinion(page, handlers):
    path = "/api/errands/4/workflow"
    progress = {**DEMO[path]["json"], "workflowStatus": "UNDER_REVIEW",
                "currentAction": {"id": 41, "status": "ESCALATED"},
                "permissions": {"canSubmitOpinion": True}}
    handlers["GET", path] = lambda r: r.fulfill(json=progress)
    opinions = "/api/errands/4/actions/41/opinions"
    handlers["GET", opinions] = lambda r: r.fulfill(json={"content": [], "page": 0, "totalPages": 0})
    login(page, "/errands/4")
    retries(page, handlers, opinions, "검토 의견", "의견 제출")


run(apply, cancel, opinion)
