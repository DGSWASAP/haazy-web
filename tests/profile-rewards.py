"""Read the rewards on a member's profile before choosing an errand."""
from urllib.parse import parse_qs, urlsplit

from isolated_web import BASE, DEMO, button, expect, login, run

PATH = "/api/users/102/profile"
BIG = 9007199254740993


def profile(items, number=0, total=0):
    return {
        "id": 102, "nickname": "합성 회원",
        "recruitingErrands": {
            "content": items, "page": number, "size": 20, "totalElements": total,
            "totalPages": (total + 19) // 20, "hasNext": (number + 1) * 20 < total,
        },
    }


def rewards_and_return(page, handlers):
    rows = [{"id": BIG + i, "title": "도서관 반납" + str(i), "price": i * 1000} for i in range(20)]
    rows[1].update(title="긴제목" * 30, price=2147483647)
    pages = [rows, [DEMO["/api/errands/7"]["json"]]]
    reads = []

    def respond(route):
        query = parse_qs(urlsplit(route.request.url).query)
        assert query["size"] == ["20"]
        number = int(query["page"][0])
        reads.append(number)
        route.fulfill(json=profile(pages[number], number, 21))

    handlers["GET", PATH] = respond
    handlers["GET", "/api/chat/rooms/5/invitations"] = lambda r: r.fulfill(json=[])
    login(page, "/chats/5/members")
    page.locator('main a[href="/members/102"]').press("Enter")
    first = page.locator(f'main a[href="/errands/{BIG}"]')
    expect(first).to_have_accessible_name("도서관 반납0 0 P")
    long = page.locator(f'main a[href="/errands/{BIG + 1}"]')
    expect(long).to_contain_text("2,147,483,647 P")
    assert long.evaluate("""el => {
        const text = el.querySelector("strong").getBoundingClientRect();
        const reward = el.querySelector(".rowend").getBoundingClientRect();
        return text.right <= reward.left && reward.right <= innerWidth && el.scrollWidth <= el.clientWidth;
    }""")
    assert reads == [0]
    button(page, "다음").press("Enter")
    row = page.locator('main a[href="/errands/7"]')
    expect(row).to_be_focused()
    expect(row).to_contain_text("300 P")
    assert reads == [0, 1]
    row.press("Enter")
    expect(page).to_have_url(BASE + "/errands/7")
    expect(page.locator("main article")).to_be_visible()
    page.go_back()
    expect(row).to_contain_text("300 P")
    expect(page.locator(".pager")).to_contain_text("2페이지")
    button(page, "이전").press("Enter")
    expect(first).to_be_focused()


def invalid_and_empty(page, handlers):
    handlers["GET", PATH] = lambda r: r.fulfill(json=profile([{"id": 7, "title": "확인 필요", "price": -1}], total=1))
    login(page, "/members/102")
    expect(page.locator("main [role=alert]")).to_contain_text("심부름 정보")
    expect(page.locator('main a[href="/errands/7"]')).to_have_count(0)
    handlers["GET", PATH] = lambda r: r.fulfill(json=profile([]))
    button(page, "다시 시도").press("Enter")
    expect(page.get_by_text("모집 중인 심부름이 없어요.", exact=True)).to_be_visible()
    expect(page.locator(".pager")).to_have_count(0)


run(rewards_and_return, invalid_and_empty)
