"""Draw and apply from the real home entry using only isolated browser responses."""
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, button, field, login, run

MATCH = "/errands/random"
ERRANDS = "/api/errands"
BLOCKS = "/api/users/me/blocks"
MINE = ERRANDS + "/me/applications"
DRAW = "레버를 눌러 랜덤 뽑기"
APPLY = "심부름 신청하기"
LONG_ID = 9007199254740993
ITEM = {**DEMO[ERRANDS + "/7"]["json"], "title": "추천 심부름", "photos": []}


def pages(*groups):
    def reply(route):
        query = parse_qs(urlsplit(route.request.url).query)
        assert query["size"] == ["100"]
        page = int(query["page"][0])
        assert route.request.headers.get("authorization", "").startswith("Bearer ")
        route.fulfill(json={
            "content": groups[page], "page": page, "size": 100, "totalPages": len(groups),
            "hasNext": page + 1 < len(groups), "totalElements": sum(map(len, groups)),
        })
    return reply


def enter(page, handlers, reduced=True):
    page.emulate_media(reduced_motion="reduce" if reduced else "no-preference")
    scripts = []
    page.on("request", lambda r: scripts.append(r.url) if "randomMatching-" in r.url else None)
    login(page, "/login")
    expect(page.locator(".showcase .offer").first).to_be_visible()
    assert not scripts
    field(page, "홈에서 검색").fill("미술실")
    page.get_by_role("link", name="랜덤 매칭", exact=True).press("Enter")
    expect(page).to_have_url(BASE + MATCH)
    expect(button(page, DRAW)).to_be_visible()
    assert scripts
    expect(page.locator(".bowl-capsule")).to_have_count(20)
    if page.viewport_size["width"] < 700:
        assert button(page, DRAW).evaluate("""el =>
            el.getBoundingClientRect().bottom <= document.querySelector(".dock").getBoundingClientRect().top""")
    handlers["GET", ERRANDS] = pages([ITEM])
    handlers["GET", ERRANDS + "/7"] = lambda r: r.fulfill(json=ITEM)


def missing_chunk(page, handlers):
    login(page, "/login")
    expect(page.locator(".showcase .offer").first).to_be_visible()
    chunk = "**/assets/randomMatching-*.js"
    page.route(chunk, lambda route: route.fulfill(status=404, body="missing"))
    calls = []
    page.on("request", lambda req: calls.append(urlsplit(req.url).path))
    page.get_by_role("link", name="랜덤 매칭", exact=True).press("Enter")
    expect(page.locator("main [role=alert]")).to_contain_text("화면을 불러오지 못했습니다.")
    page.unroute(chunk)
    button(page, "페이지 새로고침").click()
    expect(page).to_have_url(BASE + MATCH)
    expect(button(page, DRAW)).to_be_enabled()
    assert not any(path in (BLOCKS, MINE, ERRANDS) or path.endswith("/applications") for path in calls)
    assert not any(path.startswith(("/assets/boards-", "/assets/boardList-")) for path in calls)


def apply_and_retry(page, handlers):
    enter(page, handlers)
    handlers["GET", BLOCKS] = pages([], [{"userId": 888, "nickname": "차단한 사용자"}])
    handlers["GET", MINE] = pages([], [{"id": 55, "errandId": 4, "status": "APPLIED"}])
    candidates = [
        {**ITEM, "id": 1, "requesterId": 101}, {**ITEM, "id": 2, "requesterId": 888},
        {**ITEM, "id": 3, "performerId": 20}, {**ITEM, "id": 4},
        {**ITEM, "id": 5, "status": "CANCELLED"}, {**ITEM, "id": 6, "workflowStatus": "COMPLETED"},
    ]
    eligible = {**ITEM, "id": LONG_ID}
    handlers["GET", ERRANDS] = pages(candidates, [candidates[-1], eligible])
    path = ERRANDS + "/" + str(LONG_ID)
    reads, posts = [], []

    def detail(route):
        reads.append(route)
        title = "최신 제목" if len(reads) > 1 else "추첨 당시 제목"
        route.fulfill(json={**eligible, "title": title})

    handlers["GET", path] = detail
    handlers["POST", path + "/applications"] = posts.append
    button(page, DRAW).press("Enter")
    title = page.get_by_role("heading", name="최신 제목")
    expect(title).to_be_focused()
    assert len(reads) == 2 and not posts
    expect(page.get_by_role("link", name="심부름 상세 보기")).to_have_attribute("href", "/errands/" + str(LONG_ID))
    apply = button(page, APPLY)
    request_url = BASE + path + "/applications"
    for i, (response, expected) in enumerate([
        ({"status": 503, "json": {"message": "일시적인 오류"}}, "일시적인 오류"),
        ({"json": {"id": 1, "errandId": LONG_ID - 1, "status": "APPLIED"}}, "신청 결과를 확인"),
        ({"json": {"id": 1, "errandId": LONG_ID, "status": "APPLIED"}}, None),
    ], 1):
        with page.expect_request(request_url):
            apply.press("Enter")
        expect(apply).to_be_disabled()
        expect(button(page, "다시 뽑기")).to_be_disabled()
        apply.evaluate("el => el.click()")
        assert len(posts) == i
        posts[-1].fulfill(**response)
        if expected:
            expect(page.get_by_role("alert")).to_contain_text(expected)
            expect(apply).to_be_enabled()
    keys = [r.request.post_data_json for r in posts]
    assert keys[0] == keys[1] == keys[2] and list(keys[0]) == ["requestId"]
    UUID(keys[0]["requestId"])
    expect(page.get_by_text("심부름을 신청했어요")).to_be_visible()
    done = page.get_by_role("link", name="완료", exact=True)
    expect(done).to_be_focused()
    del handlers["GET", MINE]
    done.press("Enter")
    expect(page).to_have_url(BASE + "/errands/" + str(LONG_ID))
    expect(page.locator("main article")).to_be_visible()
    page.get_by_role("link", name="돌아가기", exact=True).press("Enter")
    expect(page).to_have_url(BASE + MATCH)
    expect(button(page, DRAW)).to_be_enabled()


def empty_error_and_close(page, handlers):
    page.emulate_media(reduced_motion="reduce")
    login(page, MATCH)
    draw = button(page, DRAW)
    expect(draw).to_be_visible()
    handlers["GET", ERRANDS] = pages([{**ITEM, "requesterId": 101}])
    draw.press("Space")
    expect(page.get_by_text("지금 신청할 수 있는 심부름이 없어요.")).to_be_visible()
    handlers["GET", BLOCKS] = lambda r: r.fulfill(status=503, json={"message": "차단 목록 조회 실패"})
    draw.press("Enter")
    expect(page.get_by_role("alert")).to_have_text("차단 목록 조회 실패")
    del handlers["GET", BLOCKS]
    handlers["GET", MINE] = lambda r: r.fulfill(json={"page": 0, "content": [], "totalPages": 2})
    draw.press("Enter")
    expect(page.get_by_role("alert")).to_contain_text("심부름 신청 목록 응답")
    del handlers["GET", MINE]
    handlers["GET", ERRANDS] = pages([ITEM], [ITEM])
    draw.press("Enter")
    expect(page.get_by_role("alert")).to_contain_text("목록이 반복")
    handlers["GET", ERRANDS] = pages([ITEM, {**ITEM, "id": 8}])
    handlers["GET", ERRANDS + "/8"] = lambda r: r.fulfill(status=404, json={})
    handlers["GET", ERRANDS + "/7"] = lambda r: r.fulfill(json={**ITEM, "performerId": 204})
    draw.press("Enter")
    expect(page.get_by_text("지금 신청할 수 있는 심부름이 없어요.")).to_be_visible()
    handlers["GET", ERRANDS] = pages([ITEM])
    for changed in [{"status": "COMPLETED"}, {"requesterId": 999}]:
        queue = [ITEM, {**ITEM, **changed}]
        handlers["GET", ERRANDS + "/7"] = lambda r: r.fulfill(json=queue.pop(0))
        draw.press("Enter")
        expect(page.locator(".capsule-message")).to_contain_text("모집이 끝났어요")
        assert not queue
        expect(button(page, APPLY)).to_have_count(0)
    handlers["GET", ERRANDS + "/7"] = lambda r: r.fulfill(json=ITEM)
    handlers["POST", ERRANDS + "/7/applications"] = lambda r: r.fulfill(
        status=409, json={"code": "ERRAND_STATE_CONFLICT"})
    draw.press("Enter")
    button(page, APPLY).press("Enter")
    expect(page.locator(".capsule-message")).to_contain_text("모집이 끝났어요")
    expect(draw).to_be_enabled()


def leave_during_read(page, handlers):
    enter(page, handlers)
    pending = []
    path = ERRANDS + "/7"
    handlers["GET", path] = pending.append
    with page.expect_request(BASE + path):
        button(page, DRAW).click()
    expect(button(page, "심부름 찾는 중…")).to_be_disabled()
    del handlers["GET", ERRANDS]
    page.go_back()
    expect(field(page, "홈에서 검색")).to_have_value("미술실")
    page.go_forward()
    expect(button(page, DRAW)).to_be_enabled()
    handlers["GET", ERRANDS] = pages([ITEM])
    handlers["GET", path] = lambda r: r.fulfill(json={**ITEM, "title": "새 뽑기"})
    button(page, DRAW).press("Space")
    expect(page.get_by_role("heading", name="새 뽑기")).to_be_visible()
    pending[0].fulfill(json={**ITEM, "title": "떠난 화면"})
    page.get_by_role("link", name="심부름 상세 보기").click()
    expect(page.locator("main article")).to_be_visible()
    page.go_back()
    expect(button(page, DRAW)).to_be_enabled()
    del handlers["GET", ERRANDS]
    page.locator(".capsule-stage header a").click()
    expect(field(page, "홈에서 검색")).to_have_value("미술실")


def leave_during_apply(page, handlers):
    enter(page, handlers)
    pending = []
    path = ERRANDS + "/7/applications"
    handlers["POST", path] = pending.append
    button(page, DRAW).press("Enter")
    with page.expect_request(BASE + path):
        button(page, APPLY).press("Enter")
    del handlers["GET", ERRANDS]
    page.go_back()
    expect(field(page, "홈에서 검색")).to_have_value("미술실")
    page.go_forward()
    handlers["GET", ERRANDS] = pages([ITEM])
    button(page, DRAW).press("Enter")
    expect(button(page, APPLY)).to_be_enabled()
    pending[0].fulfill(json={"id": 1, "errandId": 7, "status": "APPLIED"})
    page.evaluate("sessionStorage.removeItem('haazy.web.session.v1')")
    button(page, APPLY).press("Enter")
    expect(field(page, "학교 이메일")).to_be_visible()
    assert len(pending) == 1


def touch_lever(page, handlers):
    enter(page, handlers)
    lever = button(page, "레버 당기기")
    session = page.context.new_cdp_session(page)
    session.send("Emulation.setTouchEmulationEnabled", {"enabled": True})
    requests = []
    page.on("request", lambda req: requests.append(urlsplit(req.url).path))

    # A touch drag can end with pointerup and no click. Use the browser's
    # touch input instead of dispatching a synthetic click after the gesture.
    def gesture(distance, cancel=False):
        lever.scroll_into_view_if_needed()
        box = lever.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 4

        def send(kind, dy=0):
            points = [] if kind in ("touchEnd", "touchCancel") else [{"x": x, "y": y + dy}]
            session.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

        send("touchStart")
        if distance:
            for step in range(1, 6):
                send("touchMove", distance * step / 5)
        send("touchCancel" if cancel else "touchEnd")

    gesture(-30)
    gesture(35, cancel=True)
    expect(lever).to_be_enabled()
    assert BLOCKS not in requests and MINE not in requests
    for count, distance in enumerate((45, 0), 1):
        gesture(distance)
        expect(button(page, APPLY)).to_be_enabled()
        assert requests.count(BLOCKS) == requests.count(MINE) == count
        assert requests.count(ERRANDS + "/7") == 2 * count
        button(page, "다시 뽑기").press("Enter")
        expect(lever).to_be_enabled()
    session.detach()


def panel(page, center, headline=False):
    box = page.locator(".random-matching")
    left, top, height, bottom = box.evaluate("""el => {
      const r = el.getBoundingClientRect();
      return [r.left + parseFloat(getComputedStyle(el).paddingLeft),
              r.top + scrollY, r.height, r.bottom + scrollY];
    }""")
    assert abs(page.locator(".capsule-stage header").bounding_box()["x"] - left) < 1
    if headline:
        assert abs(page.get_by_role("heading", name="오늘은 어떤 일을 하게 될까요?").bounding_box()["x"] - left) < 1
    area, item = box.bounding_box(), page.locator(center).bounding_box()
    assert abs(area["x"] + area["width"]/2 - item["x"] - item["width"]/2) < 1
    return top, height, bottom


def layout(page, handlers):
    enter(page, handlers)
    start = panel(page, ".capsule-machine", True)
    button(page, DRAW).press("Enter")
    expect(button(page, APPLY)).to_be_enabled()
    assert panel(page, ".capsule-paper") == start
    expect(button(page, DRAW)).to_have_count(0)
    button(page, "다시 뽑기").press("Enter")
    expect(button(page, DRAW)).to_be_focused()
    assert panel(page, ".capsule-machine", True) == start
    long_item = {**ITEM, "title": "오래 걸리는 심부름 " * 4, "content": "내용" * 400}
    handlers["GET", ERRANDS + "/7"] = lambda r: r.fulfill(json=long_item)
    button(page, DRAW).press("Enter")
    expect(button(page, APPLY)).to_be_enabled()
    top, height, bottom = panel(page, ".capsule-paper")
    assert abs(top - start[0]) < 1 and height > start[1] and bottom > start[2]
    assert page.locator(".capsule-paper p").evaluate("el => el.scrollHeight <= el.clientHeight + 1")
    assert page.locator(".random-matching").evaluate("el => el.scrollWidth <= el.clientWidth")
    for element in [page.get_by_role("link", name="심부름 상세 보기"), button(page, APPLY), button(page, "다시 뽑기")]:
        element.scroll_into_view_if_needed()
        expect(element).to_be_in_viewport(ratio=1)
    button(page, "다시 뽑기").click()
    expect(button(page, DRAW)).to_be_focused()
    assert panel(page, ".capsule-machine", True) == start


def animation(page, handlers):
    enter(page, handlers, reduced=False)
    initial_box = panel(page, ".capsule-machine", True)
    lever = button(page, "레버 당기기")
    box = lever.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 4
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 30, steps=4)
    page.mouse.up()
    expect(button(page, DRAW)).to_be_enabled()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 45, steps=5)
    assert "88.35" in page.locator(".lever").get_attribute("transform")
    page.mouse.up()
    skip = button(page, "결과 바로 보기")
    expect(skip).to_be_visible()
    assert panel(page, ".capsule-machine") == initial_box
    first = page.locator(".bowl-capsule").first
    initial = first.get_attribute("transform")
    expect(first).not_to_have_attribute("transform", initial)
    if page.viewport_size["width"] == 390:
        expect(page.locator(".camera.zooming")).to_have_count(1, timeout=11000)
        expect(page.locator(".chute-capsule")).not_to_have_attribute("opacity", "0")
        button(page, "캡슐 열기").press("Enter")
        expect(page.locator(".ejected-capsule rect")).not_to_have_attribute("opacity", "0")
    elif page.viewport_size["width"] == 320:
        page.emulate_media(reduced_motion="reduce")
    else:
        pending = []
        handlers["GET", ERRANDS + "/7"] = pending.append
        with page.expect_request(BASE + ERRANDS + "/7"):
            skip.press("Enter")
        expect(button(page, "모집 상태 확인 중…")).to_be_disabled()
        frozen = first.get_attribute("transform")
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r())))")
        assert first.get_attribute("transform") == frozen != initial
        pending[0].fulfill(json=ITEM)
    expect(button(page, APPLY)).to_be_enabled()
    assert panel(page, ".capsule-paper") == initial_box
    button(page, "다시 뽑기").press("Enter")
    expect(button(page, DRAW)).to_be_focused()


run(layout, apply_and_retry, empty_error_and_close, leave_during_read, leave_during_apply, touch_lever, animation, missing_chunk)
