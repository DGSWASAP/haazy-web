"""Open posts and their public authors in the isolated Vercel build."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from isolated_web import BASE, DEMO, PROFILE, button, login, run

PUBLIC = "/api/users/102/profile"
BIG = 9007199254740993


def profile(user_id, nickname, avatar, size=1):
    return {
        "id": user_id, "nickname": nickname, "avatarId": avatar,
        "recruitingErrands": {"content": [], "page": 0, "size": size, "totalPages": 0,
                              "totalElements": 0, "hasNext": False},
    }


def errand_from_list(page, handlers):
    reads = []

    def read(route):
        query = parse_qs(urlsplit(route.request.url).query)
        size = int(query["size"][0])
        reads.append(size)
        route.fulfill(json=profile(102, "구름", "heart", size))

    handlers["GET", PUBLIC] = read
    login(page, "/errands")
    card = page.locator('main a[href="/errands/6"]')
    expect(card).to_be_visible()
    assert not reads
    card.click()
    author = page.get_by_role("link", name="구름님 프로필 보기")
    expect(author.locator("strong")).to_have_text("구름")
    expect(author.locator(".avatar")).to_have_text("♥")
    expect(author).to_have_attribute("href", "/members/102")
    expect(page.locator(".post-byline .tag")).to_be_visible()
    assert reads == [1]
    if page.viewport_size["width"] < 700:
        author.locator(".avatar").tap()
    else:
        author.press("Enter")
    expect(page.locator(".profilecard h2")).to_have_text("구름")
    expect(page.locator(".profilecard .avatar")).to_have_text("♥")
    assert reads == [1, 20]
    page.locator("main a.back").click()
    expect(page).to_have_url(BASE + "/errands/6")
    expect(author).to_be_visible()
    page.locator("article .photo-open").first.click()
    button(page, "사진 닫기").click()
    expect(author).to_be_visible()
    assert reads == [1, 20, 1]


def local_and_embedded(page, handlers):
    requests = []
    page.on("request", lambda r: requests.append(r.url) if "/profile?" in r.url else None)
    handlers["GET", PROFILE] = lambda r: r.fulfill(json={
        **DEMO[PROFILE]["json"], "nickname": "봄바람", "avatarId": "clover", "name": "비공개 이름",
    })
    login(page, "/community/6")
    author = page.locator(".post-author")
    expect(author.locator("strong")).to_have_text("봄바람")
    expect(author.locator(".avatar")).to_have_text("♣")
    expect(page.locator("article")).not_to_contain_text("비공개 이름")
    expect(page.get_by_role("link", name="수정", exact=True)).to_be_visible()

    path = "/lost/items/1"
    name = "아주긴닉네임도끝까지읽히는지확인합니다"
    handlers["GET", path] = lambda r: r.fulfill(json={
        **DEMO[path]["json"], "authorNickname": name, "authorAvatarId": "star",
    })
    page.goto(BASE + "/lost/1")
    expect(author.locator("strong")).to_have_text(name)
    expect(author.locator(".avatar")).to_have_text("★")
    assert author.evaluate("a => a.scrollWidth <= a.clientWidth && a.getBoundingClientRect().right <= innerWidth")
    page.goto(BASE + "/notices/1")
    expect(author).to_have_text("Haazy 운영진")
    expect(page.locator("a.post-author")).to_have_count(0)
    assert not requests


def missing_profile(page, handlers):
    path = "/community/posts/1"
    handlers["GET", PUBLIC] = lambda r: r.fulfill(status=503, json={})
    login(page, "/community/1")
    author = page.locator(".post-author")
    expect(author.locator("strong")).to_have_text("다온")
    expect(author.locator(".avatar")).to_have_text("다")
    expect(page.locator("article .prose")).to_be_visible()
    handlers["GET", PUBLIC] = lambda r: r.fulfill(json=profile(102, "새닉네임", "star"))
    button(page, "작성자 다시 불러오기").click()
    expect(author.locator("strong")).to_have_text("새닉네임")
    expect(author.locator(".avatar")).to_have_text("★")
    handlers["GET", path] = lambda r: r.fulfill(json={
        **DEMO[path]["json"], "authorId": None, "authorNickname": None,
    })
    page.reload()
    expect(author.locator("strong")).to_have_text("작성자 정보 없음")
    expect(page.locator("a.post-author")).to_have_count(0)


def identity_and_unavailable(page, handlers):
    path = "/lost/items/3"
    handlers["GET", path] = lambda r: r.fulfill(json={**DEMO[path]["json"], "authorId": BIG})
    handlers["GET", f"/api/users/{BIG}/profile"] = lambda r: r.fulfill(json=profile(BIG, "🌱새싹", "default"))
    login(page, "/lost/3")
    author = page.locator(".post-author")
    expect(author).to_have_attribute("href", f"/members/{BIG}")
    expect(author.locator(".avatar")).to_have_text("🌱")
    expect(author.locator("strong")).to_have_text("🌱새싹")
    handlers["GET", f"/api/users/{BIG}/profile"] = lambda r: r.fulfill(json=profile(102, "다른 회원", "heart"))
    page.reload()
    expect(author.locator("strong")).to_have_text("작성자 정보 없음")
    expect(author).not_to_contain_text("다른 회원")
    handlers["GET", f"/api/users/{BIG}/profile"] = lambda r: r.fulfill(status=404, json={})
    page.reload()
    expect(author.locator("strong")).to_have_text("작성자 정보 없음")
    expect(page.locator("a.post-author")).to_have_count(0)
    expect(page.locator("article .prose")).to_be_visible()


def late_author(page, handlers):
    pending = []
    handlers["GET", PUBLIC] = pending.append
    login(page, "/errands/6")
    expect(page.locator(".post-author strong")).to_have_text("작성자 확인 중…")
    expect(page.locator("article .prose")).to_be_visible()
    page.locator("main a.back").click()
    page.locator('main a[href="/errands/5"]').click()
    expect(page.locator(".post-author strong")).to_have_text("봄이")
    pending.pop().fulfill(json=profile(102, "이전 글 작성자", "heart"))
    expect(page.locator(".post-author")).to_have_attribute("href", "/members/101")
    expect(page.locator(".post-author strong")).to_have_text("봄이")


run(errand_from_list, local_and_embedded, missing_profile, identity_and_unavailable, late_author)
