"""Exercise member and administrator navigation with decimal ticket identifiers."""
from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run

BIG = 9007199254740993
INQUIRY = {"id": BIG, "title": "합성 문의", "content": "문의 본문", "status": "OPEN"}


def listing(rows):
    return {"content": rows, "page": 0, "size": 20, "totalPages": int(bool(rows)),
            "totalElements": len(rows), "hasNext": False}


def member_inquiry(page, handlers):
    path = "/api/users/me/inquiries"
    items = []

    def submit(route):
        items.append({**INQUIRY, **route.request.post_data_json})
        route.fulfill(json=items[-1])

    handlers["GET", path] = lambda r: r.fulfill(json=listing(items))
    handlers["POST", path] = submit
    handlers["GET", f"{path}/{BIG}"] = lambda r: r.fulfill(json=items[0])
    login(page, "/me")
    page.get_by_role("link", name="내 문의", exact=True).click()
    page.get_by_role("link", name="문의 작성", exact=True).click()
    field(page, "제목").fill(INQUIRY["title"])
    field(page, "문의 내용").fill(INQUIRY["content"])
    button(page, "문의 접수").click()
    row = page.get_by_role("link", name="합성 문의")
    expect(row).to_have_attribute("href", f"/me/inquiries/{BIG}")
    row.press("Enter")
    expect(page.locator("main .prose")).to_have_text("문의 본문")
    assert len(items) == 1


def admin_ticket(page, handlers, report):
    kind = "reports" if report else "inquiries"
    path = "/api/admin/" + kind
    record = {"report": {"id": BIG, "reason": "합성 신고", "status": "PENDING",
                         "targetId": 4, "targetType": "COMMUNITY_POST"}} if report else dict(INQUIRY)
    detail = {"summary": record, "target": {"available": False}} if report else record
    handlers["GET", path] = lambda r: r.fulfill(json=listing([record]))
    handlers["GET", f"{path}/{BIG}"] = lambda r: r.fulfill(json=detail)

    def save(route):
        data = route.request.post_data_json
        if report:
            record["report"]["status"] = data["status"]
            record["resolutionNote"] = data["resolutionNote"]
        else:
            record.update(data)
        route.fulfill(json=record)

    handlers["PATCH", f"{path}/{BIG}"] = save
    login(page, "/admin")
    page.get_by_role("link", name="신고 처리" if report else "문의 처리").click()
    row = page.get_by_role("link", name="합성 신고" if report else "합성 문의")
    expect(row).to_have_attribute("href", f"/admin/{kind}/{BIG}")
    row.click()
    status = page.get_by_role("combobox", name="처리 상태", exact=True)
    status.select_option("RESOLVED" if report else "ANSWERED")
    page.locator("main textarea").fill("확인했습니다.")
    requests = []
    detail_url = BASE + f"{path}/{BIG}"
    page.on("request", lambda req: requests.append(req.method) if req.url == detail_url else None)
    button(page, "처리 결과 저장").click()
    expect(page.get_by_text("처리 결과를 저장했어요.", exact=True)).to_be_visible()
    assert requests == (["PATCH"] if report else ["GET", "PATCH"])
    expect(page.locator("main")).to_contain_text("확인했습니다.")


def admin_inquiry(page, handlers):
    admin_ticket(page, handlers, False)


def admin_report(page, handlers):
    admin_ticket(page, handlers, True)


run(member_inquiry)
run(admin_inquiry, admin_report, admin=True)
