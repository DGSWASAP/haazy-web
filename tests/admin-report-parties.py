"""Verify admin report participants; use only synthetic API responses and a local preview."""
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + os.getenv("HAAZY_PREVIEW_PORT", "4173")
PROFILE = json.loads((Path(__file__).resolve().parents[1] / "demo/responses.json").read_text())[
    "/api/users/me"
]["json"]
LARGE_ID = 9223372036854775806


def report(id, reason, target_type="COMMUNITY_POST", target_id=555, reporter=303, target_author=LARGE_ID):
    return {
        "report": {
            "id": id,
            "targetType": target_type,
            "targetId": target_id,
            "reason": reason,
            "status": "PENDING",
            "createdAt": "2026-12-10T15:00:00Z",
        },
        "reporterId": reporter,
        "targetAuthorId": target_author,
        "processedBy": None,
        "resolutionNote": None,
    }


FIRST = report(91, "합성 게시글 신고")
SECOND = report(92, "합성 회원 신고", "USER", 4040, target_author=4040)
THIRD = report(93, "합성 대상 정보 없는 신고", target_author=None)
FOURTH = report(94, "합성 회원 ID 없는 신고", "USER", 4041, target_author=None)
EMBEDDED = {**report(95, "프로필 포함"),
            "reporter": {"id": 303, "nickname": "이미 받은 신고자"},
            "targetAuthor": {"id": LARGE_ID, "nickname": "이미 받은 작성자"}}
UNAVAILABLE = {**report(96, "프로필 없음"), "reporter": None,
               "targetAuthor": {"id": 77, "nickname": "다른 회원"}}
REPORTS = [FIRST, SECOND, THIRD, FOURTH, EMBEDDED, UNAVAILABLE]


def page_data(items, size=20):
    return {"content": items, "page": 0, "size": size, "totalPages": 1, "totalElements": len(items), "hasNext": False}


def reply(route, data, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(data))


def setup(browser, grade):
    profile_reads = []
    admin_reads = []
    ctx = browser.new_context(locale="ko-KR", viewport={"width": 390, "height": 844})

    def mock(route):
        url = urlsplit(route.request.url)
        if url.hostname != "127.0.0.1" or url.port != urlsplit(BASE).port:
            return route.abort()
        path = url.path
        if path == "/api/users/me":
            return reply(route, {**PROFILE, "grade": grade})
        if path.startswith("/api/admin/reports"):
            admin_reads.append(path)
            assert grade == "ADMIN"
            if path == "/api/admin/reports":
                return reply(route, page_data(REPORTS))
            item = next(x for x in REPORTS if x["report"]["id"] == int(path.rsplit("/", 1)[1]))
            return reply(route, {"summary": item, "target": {"available": True, "title": "합성 대상", "text": None}})
        if path == "/api/users/me/reports":
            return reply(route, page_data([{**FIRST["report"], "reporterId": 303, "targetAuthorId": LARGE_ID}]))
        if path == "/api/users/me/reports/91":
            return reply(route, {**FIRST["report"], "reporterId": 303, "targetAuthorId": LARGE_ID})
        if path.endswith("/profile") and path.startswith("/api/users/"):
            user_id = int(path.split("/")[3])
            profile_reads.append(user_id)
            assert parse_qs(url.query) == {"page": ["0"], "size": ["1"]}
            if user_id == LARGE_ID:
                return reply(route, {"code": "USER_NOT_FOUND", "message": "회원 없음"}, status=404)
            return reply(route, {
                "id": user_id,
                "nickname": "합성 신고자" if user_id == 303 else "합성 대상자",
                "recruitingErrands": {**page_data([], 1), "hasNext": False},
            })
        return route.continue_()

    ctx.route("**/*", mock)
    page = ctx.new_page()
    page.goto(BASE + "/login")
    page.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
    page.get_by_label("비밀번호", exact=True).fill("demo-only")
    page.get_by_role("button", name="로그인", exact=True).click()
    page.wait_for_url(BASE + "/")
    return ctx, page, profile_reads, admin_reads


def run(browser):
    ctx, page, profiles, _ = setup(browser, "ADMIN")
    page.goto(BASE + "/admin/reports")
    first_link = page.get_by_role("link", name="합성 게시글 신고", exact=False)
    expect(first_link.get_by_text("신고자: 회원 ID 303", exact=True)).to_be_visible()
    expect(first_link.get_by_text(f"신고 대상: 회원 ID {LARGE_ID}", exact=True)).to_be_visible()
    expect(page.get_by_text("신고 대상: 회원 ID 4040", exact=True)).to_be_visible()
    expect(page.get_by_text("신고 대상: 확인할 수 없음", exact=True)).to_have_count(2)
    expect(page.get_by_text("신고 대상: 회원 ID 4041", exact=True)).to_have_count(0)
    expect(page.get_by_label("처리 상태")).to_be_visible()
    assert profiles == [], "list should not request member profiles"
    embedded = page.get_by_role("link", name="프로필 포함", exact=False)
    expect(embedded).to_contain_text("이미 받은 신고자")
    expect(embedded).to_contain_text("이미 받은 작성자")
    embedded.click()
    expect(page.get_by_text(f"이미 받은 작성자 (회원 ID {LARGE_ID})", exact=True)).to_be_visible()
    page.goto(BASE + "/admin/reports/96")
    expect(page.get_by_text("회원 ID 303", exact=True)).to_be_visible()
    expect(page.get_by_text(f"회원 ID {LARGE_ID}", exact=True)).to_be_visible()
    expect(page.get_by_text("다른 회원", exact=False)).to_have_count(0)
    assert profiles == [], "embedded or unavailable profiles need no extra request"
    page.goto(BASE + "/admin/reports")
    first_link.click()
    expect(page.get_by_text("합성 신고자 (회원 ID 303)", exact=True)).to_be_visible()
    expect(page.get_by_text(f"회원 ID {LARGE_ID}", exact=True)).to_be_visible()
    expect(page.get_by_text("합성 대상", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="처리 결과 저장", exact=True)).to_be_visible()
    assert sorted(profiles) == [303, LARGE_ID]
    page.goto(BASE + "/admin/reports/92")
    expect(page.get_by_text("합성 신고자 (회원 ID 303)", exact=True)).to_be_visible()
    expect(page.get_by_text("합성 대상자 (회원 ID 4040)", exact=True)).to_be_visible()
    ctx.close()
    print("PASS 관리자 목록 ID, 탈퇴/누락 fallback, 상세 닉네임, 요청 범위, 신고 처리 화면")

    ctx, page, profiles, admin_reads = setup(browser, "SILVER")
    page.goto(BASE + "/admin/reports")
    expect(page.get_by_role("heading", name="관리자 권한이 필요합니다.")).to_be_visible()
    page.goto(BASE + "/me/reports")
    expect(page.get_by_role("link", name="합성 게시글 신고", exact=False)).to_be_visible()
    expect(page.get_by_text("신고자", exact=False)).to_have_count(0)
    page.goto(BASE + "/me/reports/91")
    expect(page.get_by_role("heading", name="신고 상세")).to_be_visible()
    expect(page.get_by_text("신고 대상", exact=True)).to_have_count(0)
    assert profiles == [] and admin_reads == []
    ctx.close()
    print("PASS 일반 회원 관리자 접근 제한, 내 신고 화면 식별자 미노출")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"), args=["--no-sandbox"]
    )
    try:
        run(browser)
    finally:
        browser.close()
