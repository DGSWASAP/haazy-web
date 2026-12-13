"""Browser regression against a freshly seeded local Spring/MariaDB demo."""
import os, sys, re, time, uuid, struct, zlib
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
BASE="http://127.0.0.1:"+os.getenv("HAAZY_UI_PORT","5173")
suffix=str(time.time_ns())[-8:]
def png(color):
    def block(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack('>IIBBBBB',2,2,8,2,0,0,0))+block(b'IDAT',zlib.compress((b'\0'+bytes(color)*2)*2))+block(b'IEND',b'')
def sample(n,color):return {"name":n+".png","mimeType":"image/png","buffer":png(color)}
def login(page,role="학생"):
    page.goto(BASE+"/login")
    if BASE == "http://127.0.0.1:3000":
        email = "admin@dgsw.hs.kr" if role == "관리자" else "demo@dgsw.hs.kr"
        page.get_by_label("학교 이메일").fill(email)
        page.get_by_label("비밀번호",exact=True).fill("demo-only")
        page.get_by_role("button",name="로그인",exact=True).click()
    else:
        page.locator(".demologin summary").click()
        page.get_by_role("button",name=role+" 계정으로 둘러보기").click()
    expect(page.get_by_role("heading",name="홈",exact=True)).to_be_visible()
def pagego(page,path):page.goto(BASE+path)
def button(page,name):return page.get_by_role("button",name=name,exact=True)
def waittext(page,txt):expect(page.get_by_text(txt,exact=True).first).to_be_visible()
def ok(name):print("PASS",name,flush=True)
def setup(ctx):
    def guard(route):
        from urllib.parse import urlsplit
        host=urlsplit(route.request.url).hostname
        if host and host not in ("127.0.0.1","localhost"):route.abort()
        else:route.continue_()
    ctx.route("**/*",guard)
    return ctx.new_page()
from isolated_ui import require_test_listener
require_test_listener(BASE)
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN","/usr/bin/chromium"),args=["--no-sandbox"])
    main=b.new_context(viewport={"width":1440,"height":960},locale="ko-KR")
    p=setup(main);p.set_default_timeout(9000)
    p.on("dialog",lambda d:d.accept())
    p.on("pageerror",lambda e:print("PAGE ERROR",e,flush=True))
    login(p);waittext(p,"매점 가는 길에 우유 부탁해요")
    ok("로그인 및 실제 홈 데이터")
    button(p,"포스터 크게 보기").click();expect(p.locator("dialog")).to_be_visible();p.keyboard.press("Escape");expect(p.locator("dialog")).to_have_count(0)
    ok("키보드 포스터 모달")
    pagego(p,"/community/new")
    title="합성 사진 글 "+suffix
    p.get_by_label("제목",exact=True).fill(title);p.get_by_label("내용",exact=True).fill("두 사진의 첨부 순서를 확인합니다.")
    p.locator('input[type=file]').set_input_files([sample("red",(255,0,0)),sample("blue",(0,0,255))])
    expect(p.locator(".previews img")).to_have_count(2)
    button(p,"게시글 등록").click();expect(p.get_by_role("heading",name=title)).to_be_visible()
    expect(p.locator(".gallery img")).to_have_count(2)
    colors=p.locator(".gallery img").evaluate_all("""async imgs=>Promise.all(imgs.map(async img=>{await img.decode(); const c=document.createElement('canvas');const x=c.getContext('2d');x.drawImage(img,0,0);return Array.from(x.getImageData(0,0,1,1).data).slice(0,3)}))""")
    assert colors[0][0]>220 and colors[1][2]>220,colors
    postpath=p.url.removeprefix(BASE)
    pagego(p,"/community");row=p.locator("a.postrow").filter(has=p.get_by_role("heading",name=title))
    expect(row.locator("img")).to_have_attribute("src",re.compile("^blob:"));row.click();expect(p.get_by_role("heading",name=title)).to_be_visible()
    ok("두 사진 multipart → 인증 JPEG 표시 순서")
    p.get_by_role("button",name=re.compile("좋아요")).click()
    expect(p.get_by_role("button",name=re.compile("좋아요"))).to_have_attribute("aria-pressed","true")
    p.get_by_label("댓글",exact=True).fill("확인 댓글");button(p,"댓글 등록").click();waittext(p,"확인 댓글")
    button(p,"답글 보기").click();p.get_by_label("답글",exact=True).fill("확인 답글");button(p,"답글 등록").click();waittext(p,"확인 답글")
    ok("좋아요·댓글·답글")
    pagego(p,"/lost/new");p.get_by_label("제목",exact=True).fill("검수 물건 "+suffix);p.get_by_label("내용",exact=True).fill("합성 사례");p.get_by_label("장소",exact=True).fill("본관");p.get_by_label("날짜",exact=True).fill("2026-12-10")
    p.locator('input[type=file]').set_input_files(sample("lost",(50,130,80)));expect(p.locator(".previews img")).to_have_count(1)
    button(p,"게시글 등록").click();expect(p.get_by_role("heading",name="검수 물건 "+suffix)).to_be_visible();expect(p.locator(".gallery img")).to_have_count(1)
    button(p,"완료 처리").click();waittext(p,"찾았어요");ok("분실물 장소·사진·완료")
    pagego(p,"/errands/new");p.get_by_label("제목",exact=True).fill("검수 심부름 "+suffix);p.get_by_label("내용",exact=True).fill("합성 요청입니다");p.get_by_label("보상 포인트").fill("150");p.get_by_label("장소",exact=True).fill("도서관")
    button(p,"게시글 등록").click();expect(p.get_by_role("heading",name="검수 심부름 "+suffix)).to_be_visible();ok("심부름 등록·정수형 생성 응답")
    errpath=p.url.removeprefix(BASE)
    second=b.new_context(locale="ko-KR");f=setup(second);f.goto(BASE+"/login");f.get_by_label("학교 이메일").fill("classmate@dgsw.hs.kr");f.get_by_label("비밀번호",exact=True).fill("demo-only");button(f,"로그인").click();expect(f.get_by_role("heading",name="홈",exact=True)).to_be_visible()
    pagego(f,errpath);f.get_by_label("신청 메시지 (선택)").fill("도와드릴게요");button(f,"도움 신청").click();expect(button(f,"신청 취소")).to_be_visible()
    p.reload();waittext(p,"도와드릴게요");button(p,"선정").click();waittext(p,"진행중");ok("두 계정 사이 신청·선정")
    f.on("dialog",lambda d:d.accept())
    f.reload();button(f,"완료 요청").click();waittext(f,"완료 확인중")
    p.reload();button(p,"응답 보내기").click();waittext(p,"완료")
    ok("수행자 완료 요청·의뢰자 동의 및 완료")
    pagego(p,"/chats/new");p.get_by_label("회원 이름").fill("다온");button(p,"회원 검색").click();button(p,"선택").click()
    p.wait_for_url(re.compile(r"/chats/\d+$"));roompath=p.url.removeprefix(BASE);pagego(f,roompath)
    waittext(p,"실시간 연결");waittext(f,"실시간 연결")
    p.get_by_label("메시지",exact=True).fill("실시간 "+suffix);button(p,"메시지 보내기").click();waittext(f,"실시간 "+suffix);ok("두 브라우저 STOMP 대화")
    p.locator('input[type=file]').set_input_files(sample("chat",(110,0,100)));button(p,"메시지 보내기").click();expect(f.locator(".bubble img").last).to_be_visible()
    p.screenshot(path=ROOT/"review/chat-desktop.png");ok("채팅 사진")
    pagego(p,postpath);button(p,"공유").click()
    share=p.locator('select[name="room"]')
    expect(share).to_have_value("")
    share.select_option(value=roompath.split("/")[-1])
    button(p,"채팅으로 공유").click();waittext(f,title);ok("앱 호환 게시글 공유 링크")
    pagego(p,"/me/inquiries/new");p.get_by_label("제목",exact=True).fill("문의 "+suffix);p.get_by_label("문의 내용").fill("합성 문의입니다.");button(p,"문의 접수").click();waittext(p,"문의 "+suffix);ok("내 문의")
    pagego(p,"/admin");waittext(p,"관리자 권한이 필요합니다.")
    admin=b.new_context();a=setup(admin);login(a,"관리자");pagego(a,"/admin/inquiries");a.get_by_role("link",name=re.compile("문의 "+suffix)).click();a.get_by_label("처리 상태").select_option("ANSWERED");a.get_by_label("답변",exact=True).fill("확인했습니다.");button(a,"처리 결과 저장").click();waittext(a,"답변 · 확인했습니다.");ok("회원 권한 구분·관리자 문의 답변")
    pagego(a,"/notices/new")
    a.get_by_label("제목",exact=True).fill("검수 공지 "+suffix)
    a.get_by_label("본문",exact=True).fill("합성 공지 본문")
    button(a,"저장").click();waittext(a,"검수 공지 "+suffix)
    notice=a.url.removeprefix(BASE);pagego(p,notice);waittext(p,"합성 공지 본문");expect(button(p,"삭제")).to_have_count(0)
    a.get_by_role("link",name="수정",exact=True).click();a.get_by_role("textbox",name="본문",exact=True).fill("수정된 합성 본문");button(a,"저장").click();waittext(a,"수정된 합성 본문")
    p.reload();waittext(p,"수정된 합성 본문")
    a.on("dialog",lambda d:d.accept());button(a,"삭제").click();a.wait_for_url(BASE+"/notices")
    ok("관리자 공지 생성·수정·삭제 및 일반 계정 조회")
    pagego(p,"/settings/notifications");expect(p.get_by_role("checkbox").first).to_be_visible();button(p,"저장").click()
    pagego(p,"/me/points");expect(p.get_by_role("heading",name="거래 내역")).to_be_visible()
    ok("알림 설정·포인트 실조회")
    p.set_viewport_size({"width":390,"height":844});pagego(p,"/");waittext(p,"매점 가는 길에 우유 부탁해요");assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    button(p,"메뉴 열기").click();p.get_by_role("navigation",name="주 메뉴").get_by_role("link",name="커뮤니티").click();expect(p.get_by_role("heading",name="커뮤니티",exact=True)).to_be_visible();ok("390px 메뉴·수평 오버플로")
    b.close()
