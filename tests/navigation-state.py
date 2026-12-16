"""Exercise the first script fallback, home retry, and mobile keyboard navigation locally."""
from playwright.sync_api import expect

from isolated_web import BASE, DEMO, STATIC, button, login, run


def entry_script(page, handlers):
    script = "/assets/" + next((STATIC / "assets").glob("index-*.js")).name
    handlers["GET", script] = lambda r: r.abort()
    url = BASE + "/login/reset-password"
    page.goto(url)
    retry = page.get_by_role("link", name="다시 불러오기")
    expect(retry).to_be_visible()
    del handlers["GET", script]
    retry.click()
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    expect(page).to_have_url(url)
    expect(retry).to_have_count(0)


def menu_and_keyboard(page, handlers):
    login(page, "/lost/new")
    content = page.get_by_role("textbox", name="내용", exact=True)
    location = button(page, "현재 위치 사용")
    expect(location).to_be_visible()
    main = page.locator("#main")
    main.focus()
    for _ in range(15):
        page.keyboard.press("Tab")
        if page.viewport_size["width"] <= 900 and content.evaluate("e => e === document.activeElement"):
            page.wait_for_function("""() => document.activeElement.getBoundingClientRect().bottom
                <= document.querySelector('.dock').getBoundingClientRect().top""")
        if location.evaluate("button => button === document.activeElement"):
            break
    expect(location).to_be_focused()
    if page.viewport_size["width"] > 900:
        return
    rect = location.bounding_box()
    assert rect["y"] + rect["height"] <= page.locator(".dock").bounding_box()["y"]
    open_menu = button(page, "메뉴 열기")
    panel = page.get_by_role("dialog", name="탐색 메뉴")
    open_menu.click()
    expect(button(page, "메뉴 닫기")).to_have_count(1)
    page.keyboard.press("Shift+Tab")
    expect(button(panel, "로그아웃")).to_be_focused()
    page.keyboard.press("Tab")
    expect(panel.locator(".brand")).to_be_focused()
    page.keyboard.press("Escape")
    expect(open_menu).to_be_focused()
    open_menu.click()
    panel.get_by_role("link", name="홈", exact=True).press("Enter")
    expect(main).to_be_focused()
    expect(page).to_have_url(BASE + "/")
    depth = page.evaluate("history.length")
    open_menu.click()
    panel.get_by_role("link", name="홈", exact=True).press("Enter")
    expect(panel).to_have_count(0)
    expect(open_menu).to_be_focused()
    assert not page.locator(".workspace[inert]").count()
    assert page.evaluate("history.length") == depth
    top_logo = page.locator(".crumbbrand")
    side_logo = page.locator(".sidebar .brand")
    page.set_viewport_size({"width": 900, "height": 720})
    expect(top_logo).to_be_visible()
    expect(side_logo).to_be_hidden()
    open_menu.press("Enter")
    expect(side_logo).to_be_focused()
    page.set_viewport_size({"width": 901, "height": 720})
    expect(panel).to_have_count(0)
    expect(side_logo).to_be_visible()
    expect(top_logo).to_be_hidden()
    expect(page.locator(".crumb strong")).to_be_visible()
    expect(page.locator(".workspace[inert]")).to_have_count(0)


def list_focus(page, handlers):
    def tab_to(row):
        page.keyboard.press("Tab")
        expect(row).to_be_focused()
        assert row.evaluate("""el => {
            const style = getComputedStyle(el);
            const parent = el.closest(".roomlist") || el.parentElement;
            const box = el.getBoundingClientRect(), clip = parent.getBoundingClientRect();
            const outset = parseFloat(style.outlineOffset) + parseFloat(style.outlineWidth);
            return el.matches(':focus-visible') && parseFloat(style.outlineWidth) > 0 &&
                (getComputedStyle(parent).overflowX === 'visible' ||
                 box.left - outset >= clip.left + parent.clientLeft &&
                 box.right + outset <= clip.left + parent.clientLeft + parent.clientWidth + 1);
        }""")

    login(page, "/settings")
    page.locator(".profilemetrics a").last.focus()
    links = page.locator(".settingslayout .menucards a")
    expect(links.first).to_be_visible()
    for row in links.all():
        tab_to(row)
    if page.viewport_size["width"] <= 900:
        button(page, "메뉴 열기").press("Enter")
    page.locator('.sidebar a[href="/chats"]').press("Enter")
    room = page.locator(".roomrow").first
    expect(room).to_be_visible()
    page.get_by_label("검색", exact=True).focus()
    toggle = button(page, "대화방 정보 버튼 표시")
    tab_to(toggle)
    expect(toggle).to_have_attribute("aria-pressed", "false")
    tab_to(room)
    page.keyboard.press("Shift+Tab")
    expect(toggle).to_be_focused()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    tab_to(room)
    tab_to(page.locator('.roomline a[href$="/members"]').first)


def home_controls(page, handlers):
    points = "/api/points/me/summary"
    calls = []

    def summary(route):
        calls.append(route)
        if len(calls) > 1:
            route.fulfill(json=DEMO[points]["json"])

    handlers["GET", points] = summary
    login(page, "/")
    expect(page.locator(".showcase .offer").first).to_be_visible()
    main = page.get_by_role("main")
    post = main.locator(".postrow").first
    expect(post).to_be_visible()
    expect(post.get_by_role("complementary")).to_have_count(0)
    assert post.aria_snapshot().splitlines()[0].count(post.locator("h3").inner_text()) == 1
    if page.viewport_size["width"] > 900:
        expect(page.get_by_role("complementary", name="탐색 메뉴")).to_be_visible()
        expect(page.get_by_role("complementary", name="내 정보와 소식")).to_be_visible()
    expect(main.get_by_role("link", name="심부름 전체보기", exact=True)).to_have_count(2)
    for name, path in [("분실물·습득물", "/lost"), ("커뮤니티", "/community"), ("공지사항", "/notices")]:
        link = main.get_by_role("link", name=name + " 전체보기", exact=True)
        expect(link).to_have_attribute("href", path)
    poster = button(page, "포스터 크게 보기")
    description = page.locator(".posterpanel [aria-live=polite]")
    original = page.viewport_size
    if original["width"] == 320:
        page.set_viewport_size({"width": 568, "height": 320})
    for index, key in [(3, "Escape"), (4, "Enter")]:
        expect(description).to_contain_text(f"9장 중 {index}번째")
        expect(poster).to_have_accessible_description(description.inner_text())
        poster.press("Enter")
        dialog = page.get_by_role("dialog", name=f"홍보 포스터 {index}번")
        expect(dialog).to_be_visible()
        expect(description).to_contain_text(dialog.get_by_role("img").get_attribute("alt"))
        close = button(page, "닫기")
        expect(close).to_be_focused()
        page.wait_for_function("() => document.querySelector('.posterlarge')?.naturalHeight")
        assert dialog.evaluate("""el => {
            const box = el.getBoundingClientRect(), close = el.querySelector('button').getBoundingClientRect();
            return el.scrollHeight <= el.clientHeight + 1 && close.bottom + 6 <= box.bottom;
        }""")
        close.press(key)
        expect(poster).to_be_focused()
        button(page, "다음 포스터").press("Enter")
        expect(button(page, "다음 포스터")).to_be_focused()
    if page.viewport_size != original:
        page.set_viewport_size(original)
    if page.viewport_size["width"] < 701:
        assert not calls
        width = 901 if page.viewport_size["width"] == 320 else 1168
        page.set_viewport_size({"width": width, "height": 900})
    balance = page.locator(".balance")
    expect(balance.get_by_role("status")).to_be_visible()
    pending_height = balance.bounding_box()["height"]
    assert len(calls) == 1
    calls[0].fulfill(status=503, json={})
    alert = balance.get_by_role("alert")
    expect(alert).to_be_visible()
    label = balance.get_by_text("내 포인트", exact=True).bounding_box()
    assert alert.bounding_box()["y"] >= label["y"] + label["height"]
    alert.get_by_role("button", name="다시 시도").press("Enter")
    expect(page.locator("a.balance b")).to_be_visible()
    assert abs(balance.bounding_box()["height"] - pending_height) <= 1
    expect(page).to_have_url(BASE + "/")
    assert len(calls) == 2


def home_errand_states(page, handlers):
    path = "/api/errands"
    reads = []
    handlers["GET", path] = reads.append
    with page.expect_request(BASE + path + "?*"):
        login(page, "/login")
    stream = page.locator(".homestream")
    expect(stream.locator(".postrow").first).to_be_visible()
    expect(stream.get_by_role("status")).to_have_count(1)
    reads[0].fulfill(status=503, json={})
    expect(stream.get_by_role("alert")).to_have_count(1)
    with page.expect_request(BASE + path + "?*"):
        button(stream, "다시 시도").press("Enter")
    reads[1].fulfill(json=DEMO[path + "?page=0&size=20"]["json"])
    expect(stream.locator(".offerlist .offer")).to_have_count(3)
    search = page.get_by_role("textbox", name="홈에서 검색")
    search.fill("필통")
    expect(stream.get_by_role("link", name="심부름 전체보기")).to_have_count(1)
    expect(stream.locator("a[href^='/lost/']").first).to_be_in_viewport()
    search.fill("우유")
    expect(stream.locator('a[href^="/errands/"]')).to_have_count(1)
    search.fill("")
    expect(stream.locator(".showcase .offer")).to_have_count(3)
    expect(stream.locator(".offerlist .offer")).to_have_count(3)
    assert len(reads) == 2


def home_search_carousel(page, handlers):
    login(page, "/login")
    track = page.locator(".showcase")
    cards = track.get_by_role("link")
    search = page.get_by_role("textbox", name="홈에서 검색")
    next_card = button(page, "다음 심부름")
    expect(cards).to_have_count(3)
    search.fill("우유")
    expect(cards).to_have_count(1)
    expect(next_card).to_have_count(0)
    search.fill("")
    expect(cards).to_have_count(3)
    if page.viewport_size["width"] < 701:
        # The focused card, including its focus ring, must fit inside the scrollport.
        cards.first.focus()
        for key, index in (("Tab", 1), ("Tab", 2), ("Shift+Tab", 1), ("Shift+Tab", 0)):
            page.keyboard.press(key)
            card = cards.nth(index)
            expect(card).to_be_focused()
            assert card.evaluate("""el => {
                const r = el.getBoundingClientRect(), s = getComputedStyle(el);
                const t = el.parentElement.getBoundingClientRect();
                const edge = parseFloat(s.outlineWidth) + parseFloat(s.outlineOffset);
                return r.left - edge >= t.left - 1 && r.right + edge <= t.right + 1 &&
                    r.top - edge >= t.top - 1 && r.bottom + edge <= t.bottom + 1;
            }""")
        expect(button(page, "자동 넘김 시작")).to_be_visible()
        page.emulate_media(reduced_motion="reduce")
        next_card.press("Enter")
        expect(track).not_to_have_js_property("scrollLeft", 0)
        assert track.evaluate("el => el.scrollLeft") > 5
    else:
        expect(next_card).to_have_count(0)


def short_viewport_cards(page, handlers):
    page.set_viewport_size({"width": min(page.viewport_size["width"], 640), "height": 256})
    login(page, "/login")
    for selector in (".showcase .offer", ".boardtiles .offer"):
        cards = page.locator(selector)
        expect(cards.first).to_be_visible()
        cards.first.focus()
        page.keyboard.press("Tab")
        expect(cards.nth(1)).to_be_focused()
        assert cards.nth(1).evaluate("""el => {
            const r = el.getBoundingClientRect(), dock = document.querySelector(".dock").getBoundingClientRect();
            return r.top >= 6 && r.bottom + 6 <= dock.top;
        }""")
        if selector.startswith(".showcase"):
            poster = button(page, "포스터 크게 보기")
            poster.focus()
            expect(poster).to_be_in_viewport(ratio=1)
            assert poster.evaluate("""el =>
                el.getBoundingClientRect().bottom + 6 <= document.querySelector('.dock').getBoundingClientRect().top
            """)
            page.locator('.dock a[href="/explore"]').press("Enter")
            button(page, "심부름").press("Enter")
    cards.nth(1).press("Enter")
    expect(page.locator("main article")).to_be_visible()


def return_to_results(page, handlers):
    login(page, "/login")
    search = page.get_by_role("textbox", name="홈에서 검색")
    search.fill("우유")
    card = page.locator(".showcase .offer")
    for use_browser in (True, False):
        expect(card).to_have_count(1)
        card.click()
        back = page.locator("main a.back")
        expect(back).to_be_visible()
        if use_browser:
            page.go_back()
        else:
            back.press("Enter")
        expect(page).to_have_url(BASE + "/")
        expect(search).to_have_value("우유")
    menu = ".dock" if page.viewport_size["width"] <= 900 else ".sidebar"
    page.locator(menu + ' a[href="/explore"]').click()
    lost = button(page, "분실물")
    lost.click()
    row = page.locator(".boardtiles a").first
    detail = row.get_attribute("href")
    row.click()
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/explore")
    expect(lost).to_have_attribute("aria-pressed", "true")
    page.goto(BASE + detail)
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/lost")


def member_return(page, handlers):
    api = "/api/users/102/profile"
    handlers["GET", api] = lambda r: r.fulfill(status=503, json={})
    handlers["GET", "/api/chat/rooms/5/invitations"] = lambda r: r.fulfill(json=[])
    login(page, "/chats/5/members")
    page.locator('main a[href="/members/102"]').press("Enter")
    expect(page.locator("main [role=alert]")).to_be_visible()
    back = page.locator("main a.back")
    expect(back).to_have_attribute("href", "/chats/5/members")
    back.press("Enter")
    expect(page).to_have_url(BASE + "/chats/5/members")
    handlers["GET", api] = lambda r: r.fulfill(json={
        "id": 102, "nickname": "합성 부원",
        "recruitingErrands": {"page": 0, "size": 20, "totalPages": 0, "totalElements": 0,
                              "content": [], "hasNext": False},
    })
    page.go_forward()
    page.get_by_role("link", name="회원 신고").press("Enter")
    expect(back).to_have_attribute("href", "/members/102")
    back.press("Enter")
    expect(back).to_have_attribute("href", "/chats/5/members")
    back.press("Enter")
    expect(page).to_have_url(BASE + "/chats/5/members")
    page.goto(BASE + "/members/102")
    expect(page.locator(".profilecard")).to_be_visible()
    expect(back).to_have_count(0)


def late_inquiry(page, handlers):
    path = "/api/chat/rooms/inquiries/lost-items/1"
    room = {**DEMO["/api/chat/rooms/5"]["json"], "kind": "LOST_ITEM", "contextId": 1}
    pending = []
    handlers["POST", path] = pending.append
    handlers["PUT", "/api/chat/rooms/5/read"] = lambda r: r.fulfill(status=204)
    login(page, "/lost/1")
    with page.expect_request(BASE + path):
        button(page, "문의 채팅").click()
    menu = ".dock" if page.viewport_size["width"] <= 900 else ".sidebar"
    page.locator(menu + ' a[href="/write"]').click()
    page.get_by_role("link", name="커뮤니티 글").click()
    title = page.get_by_label("제목", exact=True)
    title.fill("작성 중인 글")
    with page.expect_event("requestfinished", predicate=lambda r: r.url == BASE + path):
        pending.pop().fulfill(json=room)
    page.get_by_role("textbox", name="내용", exact=True).fill("계속 작성")
    expect(page).to_have_url(BASE + "/community/new")
    expect(title).to_have_value("작성 중인 글")
    handlers["POST", path] = lambda r: r.fulfill(json=room)
    page.goto(BASE + "/lost/1")
    button(page, "문의 채팅").click()
    expect(page).to_have_url(BASE + "/chats/5")


run(entry_script, menu_and_keyboard, list_focus, home_controls, home_errand_states, home_search_carousel,
    short_viewport_cards, return_to_results, member_return, late_inquiry)
