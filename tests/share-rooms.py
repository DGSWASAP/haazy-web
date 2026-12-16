"""Share through the normal post UI with synthetic rooms. Every write is intercepted locally."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, button, login, run

ROOMS = "/api/chat/rooms/my/page"
ONE, TWO, THREE = 1, 5, 9223372036854775691
POST = "/community/1"


def messages(number):
    return f"/api/chat/rooms/{number}/messages"


def listing(ids, page=0, more=False):
    return {
        "content": [{"id": value, "kind": "GROUP", "name": "같은 모임" if value < 10 else "세 번째 모임"}
                    for value in ids],
        "page": page, "size": 20, "hasNext": more, "totalPages": page + 1 + int(more),
        "totalElements": page * 20 + len(ids) + int(more),
    }


def confirm(route, number):
    route.fulfill(json={**route.request.post_data_json, "chatRoomId": number, "id": 41})


def start(page, handlers, get=None):
    handlers["GET", ROOMS] = get or (lambda route: route.fulfill(json=listing([ONE, TWO, THREE])))
    login(page, POST)
    button(page, "공유").press("Enter")
    box = page.get_by_role("combobox", name="공유할 대화방")
    expect(box).to_be_enabled()
    return box


def add(page, box, number):
    box.select_option(value=str(number))
    button(page, "대화방 추가").press("Enter")
    expect(box).to_have_value("")
    expect(box).to_be_focused()
    expect(box.locator(f'option[value="{number}"]')).to_have_count(0)


def multiple_pages(page, handlers):
    calls, requests = [], []

    def rooms(route):
        query = parse_qs(urlsplit(route.request.url).query)
        index = int(query["page"][0])
        assert query["size"] == ["20"]
        calls.append(index)
        route.fulfill(json=listing([TWO, THREE], 1) if index else listing([ONE, TWO], more=True))

    def sent(route, number):
        requests.append((number, route.request.post_data_json))
        confirm(route, number)

    handlers["POST", messages(ONE)] = lambda r: sent(r, ONE)
    handlers["POST", messages(THREE)] = lambda r: sent(r, THREE)
    box = start(page, handlers, rooms)
    assert calls == [0]
    add(page, box, ONE)
    button(page, "대화방 더 보기").press("Enter")
    expect(box.locator("option")).to_have_count(3)
    expect(button(page, "대화방 더 보기")).to_have_count(0)
    assert calls == [0, 1]
    box.select_option(value=str(THREE))
    button(page, "2개 대화방에 공유").press("Enter")
    receipt = page.locator(".share [role=status] a")
    expect(receipt).to_have_count(2)
    expect(receipt.first).to_have_attribute("href", "/chats/1")
    expect(receipt.last).to_have_attribute("href", f"/chats/{THREE}")
    expect(page).to_have_url(BASE + POST)
    assert [number for number, _ in requests] == [ONE, THREE]
    left, right = [body for _, body in requests]
    assert left["requestId"] != right["requestId"]
    assert left["content"] == right["content"] and left["content"].endswith("?postId=1")


def partial_retry(page, handlers):
    calls = []

    def sent(route, number):
        calls.append((number, route.request.post_data_json))
        if number == ONE and len(calls) == 1:
            return route.fulfill(status=503, json={})
        confirm(route, number)

    handlers["POST", messages(ONE)] = lambda r: sent(r, ONE)
    handlers["POST", messages(TWO)] = lambda r: sent(r, TWO)
    box = start(page, handlers)
    add(page, box, ONE)
    box.select_option(value=str(TWO))
    button(page, "2개 대화방에 공유").click()
    expect(page.locator(".share [role=alert]")).to_contain_text("1개 대화방")
    expect(page.locator(".share [role=status] a")).to_have_attribute("href", "/chats/5")
    expect(page.locator(".share strong")).to_contain_text("방 번호 1")
    expect(box.locator('option[value="5"]')).to_have_count(0)
    button(page, "채팅으로 공유").press("Enter")
    expect(page.locator(".share [role=alert]")).to_have_count(0)
    expect(page.locator(".share [role=status] a")).to_have_attribute("href", "/chats/1")
    assert [number for number, _ in calls] == [ONE, TWO, ONE]
    assert calls[0] == calls[2]


def close_during_send(page, handlers):
    pending = []
    handlers["POST", messages(ONE)] = pending.append
    box = start(page, handlers)
    add(page, box, ONE)
    box.select_option(value=str(TWO))
    with page.expect_request(BASE + messages(ONE)):
        button(page, "2개 대화방에 공유").click()
    expect(box).to_be_disabled()
    button(page, "공유").press("Enter")
    confirm(pending.pop(), ONE)
    button(page, "공유").press("Enter")
    expect(page.locator(".share [role=status] a")).to_have_attribute("href", "/chats/1")
    expect(box).to_be_enabled()
    expect(page).to_have_url(BASE + POST)
    # A POST to the second room would fail the fixture harness.


def remove_destination(page, handlers):
    box = start(page, handlers)
    add(page, box, THREE)
    add(page, box, TWO)
    box.select_option(value=str(ONE))
    button(page, "세 번째 모임 선택 해제").press("Enter")
    expect(box).to_be_focused()
    expect(box).to_have_value(str(ONE))
    box.select_option(value="")
    expect(box.locator(f'option[value="{THREE}"]')).to_have_count(1)
    expect(page.locator(".share strong")).to_contain_text("방 번호 5")
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=listing([ONE]))
    button(page, "공유").press("Enter")
    button(page, "공유").press("Enter")
    expect(box.locator("option")).to_have_count(2)
    expect(page.locator(".share strong")).to_have_count(0)
    button(page, "채팅으로 공유").click()
    assert not box.evaluate("e => e.validity.valid")


def more_failed(page, handlers):
    calls = []

    def rooms(route):
        index = int(parse_qs(urlsplit(route.request.url).query)["page"][0])
        calls.append(index)
        if not index:
            return route.fulfill(json=listing([ONE], more=True))
        route.fulfill(status=503 if len(calls) == 2 else 403, json={})

    box = start(page, handlers, rooms)
    add(page, box, ONE)
    button(page, "대화방 더 보기").click()
    expect(page.locator(".share [role=alert]")).to_be_visible()
    expect(box).to_be_enabled()
    expect(page.locator(".share strong")).to_have_text("같은 모임")
    button(page, "다시 불러오기").click()
    expect(box).to_have_count(0)
    expect(page.locator(".share strong")).to_have_count(0)
    expect(page.locator(".share [role=alert]")).to_be_visible()
    assert calls == [0, 1, 1]


def cancel_page(page, handlers):
    pending = []
    box = start(page, handlers, lambda r: r.fulfill(json=listing([ONE], more=True)))
    handlers["GET", ROOMS] = pending.append
    with page.expect_request(BASE + ROOMS + "?page=1&size=20"):
        button(page, "대화방 더 보기").click()
    with page.expect_event("requestfailed", predicate=lambda r: urlsplit(r.url).path == ROOMS):
        button(page, "공유").press("Enter")
    pending.pop().abort()
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=listing([THREE]))
    button(page, "공유").press("Enter")
    expect(box).to_be_enabled()
    expect(box.locator(f'option[value="{THREE}"]')).to_have_count(1)


def denied_during_send(page, handlers):
    pending = []
    handlers["POST", messages(ONE)] = pending.append
    box = start(page, handlers)
    add(page, box, ONE)
    box.select_option(value=str(TWO))
    submit = button(page, "2개 대화방에 공유")
    with page.expect_request(BASE + messages(ONE)):
        submit.press("Enter")
    expect(box).to_be_disabled()
    assert len(pending) == 1
    pending.pop().fulfill(status=403, json={})
    expect(page.locator(".share [role=alert]")).to_contain_text("2개 대화방")
    expect(submit).to_be_enabled()
    expect(page.locator(".share [role=status] a")).to_have_count(0)


def removed_while_sending(page, handlers):
    pending = []
    handlers["POST", messages(ONE)] = pending.append
    box = start(page, handlers)
    add(page, box, ONE)
    box.select_option(value=str(TWO))
    with page.expect_request(BASE + messages(ONE)):
        button(page, "2개 대화방에 공유").press("Enter")
    button(page, "공유").press("Enter")
    handlers["GET", ROOMS] = lambda r: r.fulfill(json=listing([THREE]))
    with page.expect_response(BASE + ROOMS + "*"):
        button(page, "공유").press("Enter")
    expect(box.locator("option")).to_have_count(2)
    pending.pop().fulfill(status=503, json={})
    expect(box).to_be_enabled()
    expect(page.locator(".share strong")).to_have_count(0)
    expect(box).to_have_value("")
    expect(button(page, "2개 대화방에 공유")).to_have_count(0)
    button(page, "채팅으로 공유").click()
    assert not box.evaluate("e => e.validity.valid")


def missing_picker(page, handlers):
    page.route("**/assets/shareRooms-*.js", lambda r: r.abort())
    login(page, POST)
    button(page, "공유").click()
    expect(page.locator(".share [role=alert]")).to_contain_text("공유 화면을 불러오지 못했어요.")
    expect(button(page, "웹 링크 복사")).to_be_enabled()
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    expect(page).to_have_url(BASE + POST)


run(multiple_pages, partial_retry, close_during_send, remove_destination, more_failed, cancel_page,
    denied_during_send, removed_while_sending, missing_picker)
