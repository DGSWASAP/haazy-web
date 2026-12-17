"""Display a public byline without delaying the article or duplicating the profile read."""
import re
import secrets

from playwright.sync_api import expect
from isolated_web import BASE, DEMO, PROFILE, button, field, login, run

PUBLIC = "/api/users/102/profile"
BIG = 9007199254740993
DETAIL = "/api/errands/17"
ERRAND = {**DEMO["/api/errands/1"]["json"], "id": 17, "photos": [], "title": "합성 심부름",
          "name": "비공개 이름", "email": "private@example.invalid"}


def profile(user=102, nickname="구름", avatar="heart"):
    return {
        "id": user, "nickname": nickname, "avatarId": avatar,
        "recruitingErrands": {"content": [], "page": 0, "size": 20, "totalPages": 0,
                              "totalElements": 0, "hasNext": False},
    }


def errand_from_list(page, handlers):
    reads = []

    def read(route):
        reads.append(route.request.url)
        route.fulfill(json=profile())

    handlers["GET", PUBLIC] = read
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=ERRAND)
    handlers["GET", "/api/errands"] = lambda r: r.fulfill(json={"content": [ERRAND], "number": 0, "totalPages": 1})
    login(page, "/errands")
    card = page.locator('main a[href="/errands/17"]')
    expect(card).to_be_visible()
    assert not reads
    card.click()
    author = page.get_by_role("link", name="구름님 프로필 보기")
    expect(author.locator("strong")).to_have_text("구름")
    expect(author.locator(".avatar")).to_have_text("♥")
    expect(author).to_have_attribute("href", "/members/102")
    expect(page.locator("article .tag")).to_be_visible()
    expect(page.locator("article")).not_to_contain_text("비공개 이름")
    expect(page.locator("article")).not_to_contain_text("@")
    assert reads == [BASE + PUBLIC + "?page=0&size=20"]
    if page.viewport_size["width"] == 320:
        author.locator(".avatar").tap()
    elif page.viewport_size["width"] == 390:
        author.locator("strong").tap()
    else:
        author.press("Enter")
    expect(page.locator(".profilecard h2")).to_have_text("구름")
    expect(page.locator(".profilecard .avatar")).to_have_text("♥")
    assert len(reads) == 2
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/errands/17")
    expect(author).to_be_visible()


def pending_click(page, handlers):
    pending = []
    handlers["GET", PUBLIC] = pending.append
    handlers["GET", DETAIL] = lambda r: r.fulfill(json=ERRAND)
    with page.expect_request(BASE + PUBLIC + "?page=0&size=20"):
        login(page, "/errands/17")
    expect(page.locator(".post-author strong")).to_have_text("작성자 확인 중…")
    expect(page.locator("article .prose")).to_be_visible()
    page.locator(".post-author").click()
    expect(page).to_have_url(BASE + "/members/102")
    expect(page.get_by_role("heading", name="회원 프로필")).to_be_visible()
    pending[0].fulfill(json=profile())
    expect(page.locator(".profilecard h2")).to_have_text("구름")
    assert len(pending) == 1


def embedded_and_own(page, handlers):
    reads = []
    page.on("request", lambda r: reads.append(r.url) if "/profile?" in r.url else None)
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={
        **DEMO[PROFILE]["json"], "nickname": "봄바람", "avatarId": "clover", "name": "비공개 이름",
    })
    login(page, "/errands/5")
    author = page.locator(".post-author")
    expect(author.locator("strong")).to_have_text("봄바람")
    expect(author.locator(".avatar")).to_have_text("♣")
    expect(page.locator("article")).not_to_contain_text("비공개 이름")
    expect(page.get_by_role("link", name="수정", exact=True)).to_be_visible()
    name = "아주긴닉네임도끝까지읽히는지확인합니다" * 3
    handlers["GET", DETAIL] = lambda r: r.fulfill(json={**ERRAND, "requesterNickname": name, "requesterAvatarId": "star"})
    page.goto(BASE + "/errands/17")
    expect(author.locator("strong")).to_have_text(name)
    expect(author.locator(".avatar")).to_have_text("★")
    assert author.evaluate("""a => a.scrollWidth <= a.clientWidth && a.getBoundingClientRect().right <= innerWidth
        && a.querySelector('strong').getBoundingClientRect().left >= a.querySelector('.avatar').getBoundingClientRect().right""")
    for path, url in [("/lost/items/1", "/lost/1"), ("/community/posts/1", "/community/1")]:
        handlers["GET", path] = lambda r: r.fulfill(json={
            **DEMO[path]["json"], "authorNickname": "글쓴이", "authorAvatarId": "heart",
        })
        page.goto(BASE + url)
        expect(author.locator("strong")).to_have_text("글쓴이")
        expect(author.locator(".avatar")).to_have_text("♥")
    page.goto(BASE + "/notices/1")
    expect(page.locator("main .prose")).to_be_visible()
    expect(author).to_have_count(0)
    assert not reads


def missing_fields(page, handlers):
    path = "/community/posts/1"
    handlers["GET", PUBLIC] = lambda r: r.fulfill(status=503, json={})
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], "authorNickname": "글의 닉네임"})
    login(page, "/community/1")
    author = page.locator(".post-author")
    expect(author.locator("strong")).to_have_text("글의 닉네임")
    expect(page.locator("article .prose")).to_be_visible()
    handlers["GET", PUBLIC] = lambda r: r.fulfill(json=profile())
    button(page, "작성자 다시 불러오기").click()
    expect(author.locator(".avatar")).to_have_text("♥")
    expect(author.locator("strong")).to_have_text("글의 닉네임")
    handlers["GET", path] = lambda r: r.fulfill(json={
        **DEMO[path]["json"], "authorId": None, "authorNickname": None, "authorName": "비공개 이름",
    })
    page.reload()
    expect(author.locator("strong")).to_have_text("작성자 정보 없음")
    expect(page.locator("a.post-author")).to_have_count(0)
    expect(page.locator("article")).not_to_contain_text("비공개 이름")


def identity_and_unavailable(page, handlers):
    path = "/lost/items/3"
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], "authorId": BIG})
    api = f"/api/users/{BIG}/profile"
    handlers["GET", api] = lambda r: r.fulfill(json=profile(BIG))
    login(page, "/lost/3")
    author = page.locator(".post-author")
    expect(author).to_have_attribute("href", f"/members/{BIG}")
    expect(author.locator(".avatar")).to_have_text("♥")
    expect(author.locator("strong")).to_have_text("구름")
    handlers["GET", api] = lambda r: r.fulfill(json=profile(102, "다른 회원"))
    page.reload()
    expect(author.locator("strong")).to_have_text("작성자 정보 없음")
    expect(author).not_to_contain_text("다른 회원")
    for status in (403, 404):
        handlers["GET", api] = lambda r: r.fulfill(status=status, json={})
        page.reload()
        expect(author.locator("strong")).to_have_text("작성자 정보 없음")
        expect(page.locator("a.post-author")).to_have_count(0)
        expect(page.locator("article .prose")).to_be_visible()


def invalid_ids(page, handlers):
    requests = []
    page.on("request", lambda r: requests.append(r.url) if "/profile?" in r.url else None)
    handlers["GET", DETAIL] = lambda r: r.fulfill(json={**ERRAND, "requesterId": "9223372036854775808"})
    login(page, "/errands/17")
    author = page.locator(".post-author strong")
    expect(author).to_have_text("작성자 정보 없음")
    expect(page.locator("a.post-author")).to_have_count(0)
    path = "/lost/items/1"
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], "authorId": "bad"})
    page.goto(BASE + "/lost/1")
    expect(page.locator("article .prose")).to_be_visible()
    expect(author).to_have_text("작성자 정보 없음")
    expect(page.locator("a.post-author")).to_have_count(0)
    assert not requests


def late_author(page, handlers):
    pending = []
    handlers["GET", PUBLIC] = pending.append
    with page.expect_request(BASE + PUBLIC + "?page=0&size=20"):
        login(page, "/errands/6")
    with page.expect_event("requestfailed", predicate=lambda r: PUBLIC in r.url):
        page.locator("main a.back").click()
    page.locator('main a[href="/errands/5"]').click()
    expect(page.locator(".post-author strong")).to_have_text("봄이")
    pending.pop().fulfill(json=profile(102, "이전 글 작성자"))
    expect(page.locator(".post-author")).to_have_attribute("href", "/members/101")
    expect(page.locator(".post-author strong")).to_have_text("봄이")


def switch_account(page, handlers):
    chunks = []
    page.route(re.compile(r"/assets/account-[^/]+\.js$"), lambda route: chunks.append(route))
    handlers["POST", "/auth/user/logout/current"] = lambda r: r.fulfill(status=204)
    handlers["GET", PUBLIC] = lambda r: r.fulfill(json=profile())
    login(page, "/errands/6")
    with page.expect_request(re.compile(r"/assets/account-[^/]+\.js$")):
        page.get_by_role("link", name="구름님 프로필 보기").click()
    if page.viewport_size["width"] < 700:
        button(page, "메뉴 열기").click()
    button(page, "로그아웃").click()
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={**DEMO[PROFILE]["json"], "id": 931, "grade": "BRONZE"})
    handlers["GET", PUBLIC] = lambda r: r.fulfill(status=403, json={})
    field(page, "학교 이메일").fill("second@example.invalid")
    field(page, "비밀번호").fill(secrets.token_hex(12))
    button(page, "로그인").click()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    chunks[0].fallback()
    page.locator('a[href="/errands/6"]').first.click()
    expect(page.locator(".post-author strong")).to_have_text("작성자 정보 없음")
    expect(page.locator("a.post-author")).to_have_count(0)
    expect(page.locator("main")).not_to_contain_text("구름")


run(errand_from_list, pending_click, embedded_and_own, missing_fields,
    identity_and_unavailable, invalid_ids, late_author, switch_account)
