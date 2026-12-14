"""Only show the requested post, page and application on a board."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, login, run

ERRANDS = "/api/errands"
POSTS = "/community/posts"
ITEM = DEMO[ERRANDS + "/1"]["json"]
BIG = 9007199254740993


def wrong_record(page, handlers, *, post):
    path = POSTS + "/6" if post else ERRANDS + "/1"
    record = {**DEMO[path]["json"], "title": "선택한 글", "imageUrls": [], "photos": []}
    handlers["GET", path] = lambda r: r.fulfill(json={**record, "id": 42, "title": "다른 글"})
    handlers["GET", POSTS if post else ERRANDS] = lambda r: r.fulfill(
        json=[record] if post else {"content": [record], "number": 0, "totalPages": 1})
    login(page, "/community" if post else "/errands")
    page.get_by_role("link", name="선택한 글").click()
    expect(page.locator("main [role=alert]")).to_contain_text("요청한")
    expect(page.get_by_text("다른 글")).to_have_count(0)
    expect(page.locator("article")).to_have_count(0)
    handlers["GET", path] = lambda r: r.fulfill(json=record)
    button(page, "다시 시도").click()
    expect(page.get_by_role("heading", name="선택한 글")).to_be_visible()


def community_detail(page, handlers):
    wrong_record(page, handlers, post=True)


def errand_detail(page, handlers):
    wrong_record(page, handlers, post=False)


def large_ids(page, handlers):
    item = {**ITEM, "id": BIG, "title": "큰 번호 심부름", "photos": []}
    handlers["GET", ERRANDS] = lambda r: r.fulfill(json={"content": [item], "number": 0, "totalPages": 1})
    handlers["GET", f"{ERRANDS}/{BIG}"] = lambda r: r.fulfill(json=item)
    handlers["GET", ERRANDS + "/me/applications"] = lambda r: r.fulfill(json={
        "content": [{"id": BIG + 2, "errandId": BIG, "status": "APPLIED"}], "page": 0, "totalPages": 1})
    login(page, "/errands")
    link = page.get_by_role("link", name="큰 번호 심부름")
    expect(link).to_have_attribute("href", f"/errands/{BIG}")
    link.click()
    expect(page).to_have_url(f"{BASE}/errands/{BIG}")
    expect(button(page, "신청 취소")).to_be_visible()
    expect(button(page, "도움 신청")).to_have_count(0)


def lost_ids(page, handlers):
    path = f"/lost/items/{BIG}"
    item = {**DEMO["/lost/items/3"]["json"], "id": BIG, "title": "큰 번호 분실물"}

    def save(route):
        item.update(route.request.post_data_json)
        route.fulfill(json=item)

    def complete(route):
        item["status"] = "COMPLETED"
        route.fulfill(json=item)

    handlers["GET", "/lost/items"] = lambda r: r.fulfill(json=[item])
    handlers["GET", path] = lambda r: r.fulfill(json=item)
    handlers["PATCH", path] = save
    handlers["PATCH", path + "/complete"] = complete
    login(page, "/lost")
    link = page.locator(".foundcard")
    expect(link).to_have_attribute("href", f"/lost/{BIG}")
    link.click()
    page.get_by_role("link", name="수정", exact=True).click()
    page.get_by_label("제목", exact=True).fill("바꾼 분실물 제목")
    with page.expect_request(lambda r: r.method == "PATCH" and r.url == BASE + path):
        button(page, "수정 저장").click()
    expect(page).to_have_url(f"{BASE}/lost/{BIG}")
    expect(page.get_by_role("heading", name="바꾼 분실물 제목")).to_be_visible()
    page.on("dialog", lambda d: d.accept())
    with page.expect_request(BASE + path + "/complete"):
        button(page, "완료 처리").click()
    expect(button(page, "완료 처리")).to_have_count(0)
    expect(page.get_by_role("heading", name="바꾼 분실물 제목")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)


def wrong_page(page, handlers):
    responses = [
        {"number": 0, "title": "첫 페이지"},
        {"number": 0, "title": "반복 페이지"},
        {"number": 1, "title": "다음 페이지"},
    ]

    def read(route):
        data = responses.pop(0)
        row = {**ITEM, "title": data["title"], "photos": []}
        route.fulfill(json={"content": [row], "number": data["number"], "totalPages": 2})

    handlers["GET", ERRANDS] = read
    login(page, "/errands")
    expect(page.get_by_text("첫 페이지")).to_be_visible()
    button(page, "다음").click()
    expect(page.locator("main [role=alert]")).to_contain_text("심부름 목록")
    expect(page.get_by_text("반복 페이지")).to_have_count(0)
    button(page, "다시 시도").press("Enter")
    expect(page.get_by_text("다음 페이지", exact=True)).to_be_visible()
    assert not responses


def applications(page, handlers):
    path = ERRANDS + "/5/applications"
    row = {"id": BIG, "errandId": 5, "status": "APPLIED", "applicantNickname": "합성 신청자"}
    rows = [{"content": [{**row, "errandId": 7}], "page": 0, "totalPages": 1},
            {"content": [row], "page": 0, "totalPages": 1}]
    handlers["GET", path] = lambda r: r.fulfill(json=rows.pop(0))
    login(page, "/errands/5")
    expect(page.get_by_role("alert")).to_contain_text("신청 목록")
    expect(button(page, "선정")).to_have_count(0)
    button(page, "다시 시도").click()
    expect(button(page, "선정")).to_be_enabled()
    page.on("dialog", lambda d: d.accept())
    selected = []

    def select(route):
        selected.append(route.request.url)
        route.fulfill(status=503, json={})

    handlers["POST", f"{path}/{BIG}/select"] = select
    button(page, "선정").click()
    expect(button(page, "최신 상태 확인")).to_be_visible()
    assert selected == [f"{BASE}{path}/{BIG}/select"]


def workflow(page, handlers):
    path = ERRANDS + "/5/workflow"
    progress = DEMO[path]["json"]
    handlers["GET", path] = lambda r: r.fulfill(json={**progress, "errandId": 7})
    login(page, "/errands/5")
    expect(page.get_by_role("alert")).to_contain_text("진행 정보")
    expect(page.get_by_text("취소 요청", exact=True)).to_have_count(0)
    del handlers["GET", path]
    button(page, "다시 시도").press("Enter")
    expect(page.get_by_text("취소 요청", exact=True)).to_be_visible()


def wrong_edit(page, handlers, *, errand):
    path = ERRANDS + "/5" if errand else POSTS + "/6"
    link = "/errands/5" if errand else "/community/6"
    record = DEMO[path]["json"].copy()
    writes = []

    def patch(route):
        writes.append(route.request.post_data_json)
        if len(writes) == 1:
            return route.fulfill(json={**record, "id": 42})
        record["title"] = writes[-1]["title"]
        route.fulfill(status=204)

    handlers["GET", path] = lambda r: r.fulfill(json=record)
    handlers["PATCH", path] = patch
    login(page, link)
    page.get_by_role("link", name="수정", exact=True).click()
    title = page.get_by_label("제목", exact=True)
    title.fill("변경한 제목")
    submit = button(page, "수정 저장")
    submit.press("Enter")
    expect(page.locator(".editor [role=alert]")).to_be_visible()
    expect(page).to_have_url(BASE + link + "/edit")
    expect(title).to_have_value("변경한 제목")
    expect(submit).to_be_enabled()
    submit.click()
    expect(page.get_by_role("heading", name="변경한 제목")).to_be_visible()
    assert len(writes) == 2 and writes[0] == writes[1]


def edit_errand(page, handlers):
    wrong_edit(page, handlers, errand=True)


def edit_community(page, handlers):
    wrong_edit(page, handlers, errand=False)


run(community_detail, errand_detail, large_ids, lost_ids, wrong_page, applications, workflow,
    edit_errand, edit_community)
