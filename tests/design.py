"""Real browser review of the Figma-derived layouts, backed by the local synthetic Haazy API."""
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:"+os.getenv("HAAZY_UI_PORT","5173")
REVIEW = Path(__file__).resolve().parents[1] / "review"

def launch_user(browser, email, viewport):
    ctx = browser.new_context(locale="ko-KR", viewport=viewport)
    ctx.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).hostname in (None, "localhost", "127.0.0.1") else r.abort())
    p = ctx.new_page()
    p.set_default_timeout(9500)
    p.on("dialog", lambda d: d.accept())
    p.goto(BASE+"/login")
    p.get_by_label("학교 이메일").fill(email+"@dgsw.hs.kr")
    p.get_by_label("비밀번호", exact=True).fill("demo-only")
    p.get_by_role("button", name="로그인", exact=True).click()
    expect(p.get_by_role("heading",name="홈",exact=True)).to_be_visible()
    return p

def open_route(page, path, heading):
    page.goto(BASE+path)
    expect(page.get_by_role("heading", name=heading, exact=True).first).to_be_visible()
    page.wait_for_function("!document.querySelector('main .state[role=status]')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
    assert not page.locator("main [role=alert]").count(), path

def send(p, msg):
    p.get_by_label("메시지", exact=True).fill(msg)
    p.get_by_role("button", name="메시지 보내기").click()
    expect(p.locator(".bubble").get_by_text(msg,exact=True).first).to_be_visible()

from isolated_ui import require_test_listener
require_test_listener(BASE)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN","/usr/bin/chromium"), args=["--no-sandbox"])
    desktop = {"width":1440,"height":960}
    mobile = {"width":390,"height":844}
    p = launch_user(browser,"demo",desktop)
    f = launch_user(browser,"classmate",mobile)
    for page,device in [(p,"desktop"),(f,"mobile")]:
        for path,title,file in [("/explore","전체보기","explore"),("/community/1","이번 주 독서 모임, 같이 읽을 사람?","post"),("/errands/new","심부름 글쓰기","editor"),("/me","마이페이지","profile"),("/settings","설정","settings")]:
            open_route(page,path,title)
            if path=="/explore":
                page.get_by_role("button",name="분실물",exact=True).click()
                expect(page.locator(".foundcard").first).to_be_visible()
                page.get_by_role("button",name="전체",exact=True).click()
                expect(page.locator(".boardtiles .offer").first).to_be_visible()
            page.screenshot(path=REVIEW/(file+"-"+device+".png"))
        print("PASS",device,"전체보기·필터/상세/작성/마이페이지/설정",flush=True)
    p.goto(BASE+"/chats/new")
    p.get_by_role("button",name="그룹 채팅").click()
    p.get_by_label("회원 이름").fill("다온")
    p.get_by_role("button",name="회원 검색").click()
    p.get_by_role("button",name="선택").click()
    p.get_by_label("회원 이름").fill("여울")
    p.get_by_role("button",name="회원 검색").click()
    p.get_by_role("button",name="선택").click()
    group="도서관 독서모임"
    p.get_by_label("채팅방 이름").fill(group)
    p.get_by_role("button",name="그룹 만들기").click()
    p.wait_for_url(re.compile(r"/chats/\d+$"))
    path=p.url.removeprefix(BASE)
    # A new group initially includes its selected participants. Additional members use the inbox.
    a=launch_user(browser,"admin",desktop)
    p.goto(BASE+path+"/members")
    p.get_by_label("회원 이름").fill("운영팀")
    p.get_by_role("button",name="회원 검색").click()
    p.get_by_role("button",name="초대 보내기").click()
    expect(p.get_by_text(re.compile("님에게 초대를 보냈어요"))).to_be_visible()
    expect(p.get_by_text(re.compile("초대 대기 · .*헤이지 운영팀"))).to_be_visible()
    p.reload()
    expect(p.get_by_text(re.compile("초대 대기 · .*헤이지 운영팀"))).to_be_visible()
    print("PASS 실제 초대 대기 GET·새로고침",flush=True)
    a.goto(BASE+"/inbox")
    a.locator(".inboxrow").filter(has_text=re.compile("초대")).first.get_by_role("button").first.click()
    expect(a.get_by_role("dialog",name="채팅 초대")).to_be_visible()
    a.keyboard.press("Escape")
    expect(a.get_by_role("dialog")).to_have_count(0)
    invite_button=a.locator(".inboxrow").filter(has_text=re.compile("초대")).first.get_by_role("button").first
    expect(invite_button).to_be_focused()
    invite_button.click()
    a.get_by_role("button",name="닫기",exact=True).click()
    expect(a.get_by_role("dialog")).to_have_count(0)
    invite_button.click()
    a.get_by_role("button",name="초대 수락").click()
    a.wait_for_url(BASE+path)
    p.goto(BASE+path);f.goto(BASE+path)
    send(p,"이번 모임은 목요일 방과 후에 할까요?")
    send(f,"좋아요! 도서관 창가 쪽에 자리 잡아둘게요.")
    send(p,"저는 같이 읽을 책을 가져갈게요.")
    for page,device in [(p,"desktop"),(f,"mobile")]:
        expect(page.locator(".bubble").get_by_text("저는 같이 읽을 책을 가져갈게요.",exact=True).first).to_be_visible()
        page.get_by_label("대화 내용 검색").fill("목요일")
        expect(page.locator(".bubble")).to_have_count(1)
        page.get_by_label("대화 내용 검색").fill("")
        expect(page.locator(".bubble")).to_have_count(3)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=REVIEW/("conversation-"+device+".png"))
    open_route(a,path+"/members","대화방 정보")
    leave_path="/api/chat/rooms/"+path.rsplit("/",1)[1]+"/participants/me"
    with a.expect_response(lambda r:r.url.endswith(leave_path) and r.request.method=="DELETE") as outcome:
        a.get_by_role("button",name="채팅방 나가기").click()
    assert outcome.value.ok,outcome.value.status
    print("PASS 실제 퇴장 DELETE",outcome.value.status,flush=True)
    a.wait_for_url(BASE+"/chats")
    a.reload(wait_until="domcontentloaded")
    expect(a.locator(".roomlist")).to_be_visible()
    a.wait_for_function("!document.querySelector('.roomlist [role=status]')")
    expect(a.locator('.roomlist a[href="'+path+'"]')).to_have_count(0)
    p.reload(wait_until="domcontentloaded");expect(p.locator(".bubble")).to_have_count(3)
    print("PASS 퇴장 반영·다른 멤버 기록 보존",flush=True)
    # Suppress only the isolated chat WS handshake. All message reads still hit Spring.
    f.add_init_script("""const WS=window.WebSocket;
      window.WebSocket=class extends WS { constructor(url,...args) {
        const u=new URL(url,location.href);
        super(u.pathname==='/ws' ? 'ws://127.0.0.1:1/unavailable' : url,...args);
      }};""")
    f.reload(wait_until="domcontentloaded");expect(f.get_by_text("주기 조회",exact=True)).to_be_visible(timeout=18000)
    expect(f.locator(".statuspill")).to_have_attribute("data-live","false")
    expect(f.locator(".bubble")).to_have_count(3)
    print("PASS 퇴장 후 방·다른 멤버 기록 보존, WebSocket 단절 모의 시 HTTP 조회 표시",flush=True)
    print("PASS 그룹 생성·초대·알림 수락·3계정·2폭 대화 검색",flush=True)
    if os.getenv("HAAZY_CAPTURE_REVIEW")=="1":
        import sys
        sys.path.insert(0,str(REVIEW.parent/"demo"))
        from record import capture
        # Review a genuine article with two ordinary app poster images and meaningful text.
        import io
        from PIL import Image
        p.goto(BASE+"/community/new")
        p.get_by_label("제목",exact=True).fill("축제 포스터, 어느 쪽이 더 마음에 드나요?")
        p.get_by_label("내용",exact=True).fill("동아리 부스에 붙일 포스터 두 장을 골랐어요. 친구들의 의견이 궁금해요!")
        photos=[]
        for i in (2,7):
            image=Image.open(REVIEW.parent/f"public/brand/poster-{i}.webp").convert("RGB")
            buf=io.BytesIO();image.save(buf,"JPEG")
            photos.append({"name":f"축제-{i}.jpg","mimeType":"image/jpeg","buffer":buf.getvalue()})
        p.locator('input[type=file]').set_input_files(photos)
        expect(p.locator(".previews img")).to_have_count(2)
        p.get_by_role("button",name="게시글 등록").click()
        expect(p.locator(".gallery img")).to_have_count(2)
        curated=p.url.removeprefix(BASE)
        for page,device in [(p,"desktop"),(f,"mobile")]:
            page.goto(BASE+curated)
            expect(page.locator(".gallery img")).to_have_count(2)
            page.screenshot(path=REVIEW/("post-"+device+".png"))
        capture(p,path)
    browser.close()
