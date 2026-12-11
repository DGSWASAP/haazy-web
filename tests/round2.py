"""Responsive geometry, navigation and race regressions using a loopback-only snapshot."""
import json, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from urllib.parse import urlsplit

data=json.loads((Path(__file__).resolve().parents[1]/"demo/responses.json").read_text())
base="http://127.0.0.1:"+os.getenv("HAAZY_PREVIEW_PORT","4173")
def reply(route, body):
    route.fulfill(json=body)
def visible(root, text):
    expect(root.get_by_text(text,exact=True).first).to_be_visible()
def login(p):
    p.goto(base+"/login")
    assert p.locator('meta[name="haazy-fixture"]').count() == 1, "휴대용 합성 미리보기가 필요합니다."
    email=p.get_by_label("학교 이메일")
    email.focus();expect(email).to_be_focused()
    email.fill("demo@dgsw.hs.kr")
    password=p.get_by_label("비밀번호",exact=True)
    password.fill("wrong-demo-password");p.get_by_role("button",name="로그인",exact=True).click()
    expect(p.locator("form [role=alert]")).to_be_visible()
    password.fill("demo-only")
    login_wait=[]
    p.route("**/auth/user/login",lambda route:login_wait.append(route))
    p.get_by_role("button",name="로그인",exact=True).click()
    expect(p.get_by_role("button",name="처리 중…")).to_be_disabled()
    login_wait[0].continue_()
    expect(p.locator(".offer").first).to_be_visible()
def page_width(p):
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"),p.url
def byname(p,name):
    return p.get_by_role("button",name=name,exact=True)
def above(a,b):
    x=a.bounding_box();y=b.bounding_box()
    assert x and y and x['y']+x['height']<=y['y']+1,(x,y)
def check_layout(p,width,height):
    p.set_viewport_size({"width":width,"height":height})
    p.goto(base+"/explore");expect(p.locator(".boardtiles .photohint").first).to_be_visible()
    page_width(p)
    inputbox=p.locator(".browsebar .search").bounding_box();bar=p.locator(".browsebar").bounding_box()
    if width<700:assert abs(inputbox["width"]-bar["width"])<2,(inputbox,bar)
    else:
        filters=p.locator(".browsebar .seg").bounding_box()
        assert 0<filters["x"]-inputbox["x"]-inputbox["width"]<=16
    p.goto(base+"/chats/5");visible(p,"저장된 대화")
    expect(p.locator(".bubble")).to_have_count(3)
    page_width(p)
    panel,composer,dock=p.locator(".messages"),p.locator(".composer"),p.locator(".dock")
    above(p.locator(".chatbox .tools"), panel);above(panel,composer)
    end=p.locator(".msg").last.bounding_box()
    assert composer.bounding_box()["y"]-end["y"]-end["height"]<25
    if width<700:
        above(composer,dock)
        p.get_by_label("메시지",exact=True).focus()
        reduced_height=min(height,423)
        p.set_viewport_size({"width":width,"height":reduced_height})
        p.wait_for_function(
            "height => Math.abs(parseFloat(document.documentElement.style.getPropertyValue('--chat-view')) - height) < 1",
            arg=reduced_height,
        )
        expect(dock).to_be_hidden();page_width(p)
        box=composer.bounding_box()
        assert box["y"]+box["height"]<=423,(width,box)
        above(p.locator(".chatbox .tools"),panel);above(panel,composer)
        p.set_viewport_size({"width":width,"height":height})
    # Range geometry checks that every character in the Korean word shares its line.
    lines=p.locator(".bubble").first.evaluate("""el=>{const n=el.firstChild,i=n.textContent.indexOf('할까요?'); return Array.from({length:4},(_,j)=>{let r=new Range();r.setStart(n,i+j);r.setEnd(n,i+j+1);return Math.round(r.getBoundingClientRect().top)})}""")
    assert len(set(lines))==1,lines
    print("PASS",width,"검색·대화 하단 간격·어절·가시 영역",flush=True)
def race_and_scroll(p):
    original=data["/api/chat/rooms/5/messages"]["json"][0]
    rows=[dict(original,id=i+100,content="대화 "+str(i)) for i in range(45)]
    rows[0]["content"]="https://example.invalid/"+("가"*600)
    posts=[]
    def messages(r):
        if r.request.method=="POST":
            posts.append(r.request.post_data_json["content"])
            item=dict(original,id=rows[-1]["id"]+1,content=posts[-1],requestId=r.request.post_data_json["requestId"]);rows.append(item);reply(r,item)
        else:reply(r,rows)
    p.route("**/api/chat/rooms/5/messages",messages)
    p.goto(base+"/chats/5");expect(p.locator(".bubble")).to_have_count(45)
    scroll=p.locator(".messages");p.wait_for_function("document.querySelector('.messages').scrollTop>300")
    scroll.evaluate("e=>e.scrollTop=26");p.wait_for_function("document.querySelector('.messages').scrollTop<30")
    page_width(p);rows.append(dict(original,id=200,content="새 도착"))
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    jump=byname(p,"새 메시지 보기 ↓");expect(jump).to_be_visible()
    assert abs(scroll.evaluate("e=>e.scrollTop")-26)<2
    jump.click()
    assert scroll.evaluate("e=>e.scrollHeight-e.scrollTop-e.clientHeight")<=2
    entry=p.get_by_label("메시지",exact=True);entry.fill("한글 조합")
    entry.dispatch_event("compositionstart");entry.press("Enter");assert not posts
    expect(entry).to_have_value("한글 조합")
    entry.dispatch_event("compositionend");entry.press("Enter");visible(p,"한글 조합");assert posts==["한글 조합"]
    p.get_by_label("대화 내용 검색").fill("존재하지않는검색");visible(p,"검색 결과가 없어요.")
    p.get_by_role("link",name="대화방 정보").click()
    p.go_back();expect(entry).to_be_visible();p.reload();visible(p,"한글 조합")
    print("PASS 모의 새 메시지·읽던 위치 유지·최신 이동·긴 URL·IME·빈 검색·뒤로/새로고침",flush=True)
def slow_invite(p):
    payload=data["/api/users/me/notifications?page=0&size=20"]["json"].copy()
    payload["content"]=[dict(payload["content"][0],id=901,type="CHAT_INVITATION",targetId=5,title="합성 초대",invitationStatus="PENDING",readAt="2026-12-10T00:00:00Z")]
    p.route("**/notifications?page=0&size=20", lambda r:reply(r,payload))
    pending=[]
    p.route("**/api/chat/invitations/901",lambda r:pending.append(r))
    p.goto(base+"/inbox");btn=p.get_by_role("button",name=re.compile("합성 초대"))
    btn.click();dialog=p.get_by_role("dialog");visible(dialog,"불러오는 중…");p.keyboard.press("Escape");expect(btn).to_be_focused()
    btn.click();expect(dialog).to_be_visible();p.wait_for_timeout(60)
    assert len(pending)==2
    reply(pending[1],{"roomName":"현재 초대","members":[]});visible(dialog,"현재 초대")
    reply(pending[0],{"roomName":"늦은 초대","members":[]});expect(dialog.get_by_text("늦은 초대")).to_have_count(0)
    decision=[]
    p.route("**/api/chat/invitations/901/decision",lambda r:decision.append(r))
    byname(p,"초대 수락").click();byname(p,"닫기").click();expect(dialog).to_have_count(0)
    reply(decision[0],{"id":901,"roomId":5,"status":"ACCEPTED"});p.wait_for_timeout(100)
    assert p.url.endswith("/inbox");expect(btn).to_be_focused()
    print("PASS 지연된 조회·수락 응답과 닫기·다시 열기·포커스",flush=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"),args=["--no-sandbox"])
    ctx=browser.new_context(locale="ko-KR")
    ctx.route("**/*",lambda r:r.continue_() if urlsplit(r.request.url).hostname in (None,"localhost","127.0.0.1") else r.abort())
    p=ctx.new_page();login(p)
    for w,h in [(1440,960),(390,844),(320,568)]:check_layout(p,w,h)
    race_and_scroll(p);slow_invite(p);browser.close()
