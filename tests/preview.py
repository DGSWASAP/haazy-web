"""Exercise the portable ZIP review server and normal UI contracts with synthetic responses."""
import json, os, re, struct, zlib
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:"+os.getenv("HAAZY_PREVIEW_PORT","4173")
DATA=json.loads((ROOT/"demo/responses.json").read_text())
def rec(path):return DATA[path]["json"]
def reply(r,data,status=200):r.fulfill(status=status,content_type="application/json",body=json.dumps(data))
def png():
 def block(k,data):return struct.pack(">I",len(data))+k+data+struct.pack(">I",zlib.crc32(k+data)&0xffffffff)
 return b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+block(b'IDAT',zlib.compress(b'\x00\x55\x77\x22'))+block(b'IEND',b'')
def run(p):
 errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 p.goto(URL+"/login")
 assert p.locator('meta[name="haazy-fixture"]').count() == 1, "휴대용 합성 미리보기가 필요합니다."
 p.get_by_role("link",name="회원가입",exact=True).click()
 with p.expect_response(lambda r:r.url.endswith("email-verification/send")):
  p.route("**/auth/user/email-verification/send",lambda route:reply(route,{}))
  p.get_by_label("학교 이메일").fill("student@dgsw.hs.kr");p.get_by_role("button",name="인증번호 보내기").click()
 p.route("**/auth/user/email-verification/confirm",lambda route:reply(route,{"verificationToken":"fixture-verification","expiresIn":180}))
 p.get_by_label("인증번호",exact=True).fill("123456");p.get_by_role("button",name="인증하기").click()
 p.get_by_label("이름",exact=True).fill("합성 학생");p.get_by_label("닉네임").fill("봄이")
 p.get_by_label("비밀번호",exact=True).fill("Example123!");p.get_by_label("비밀번호 확인").fill("Example123!")
 p.route("**/auth/user/signup",lambda route:reply(route,{}))
 p.get_by_role("button",name="가입하기").click();p.wait_for_url(URL+"/login")
 print("PASS mock 이메일 인증·회원가입",flush=True)
 expect(p.get_by_text("Google 연결이 설정되지 않았습니다.")).to_be_visible()
 p.reload();p.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
 p.get_by_label("비밀번호",exact=True).fill("demo-only");p.get_by_role("button",name="로그인",exact=True).click()
 expect(p.locator(".showcase .offer")).to_have_count(3)
 p.get_by_role("link",name="전체보기",exact=True).first.wait_for()
 p.goto(URL+"/explore");p.get_by_label("검색",exact=True).fill("도서관")
 expect(p.locator(".boardtiles .offer").first).to_be_visible()
 p.goto(URL+"/community");post=rec("/community/posts?page=0&size=8")[0]
 p.get_by_role("heading",name=post["title"]).click()
 expect(p.locator(".gallery img")).to_have_count(2)
 p.wait_for_function("Array.from(document.querySelectorAll('.gallery img')).every(i=>i.complete && i.naturalWidth>4)")
 p.goto(URL+"/chats");p.locator(".roomrow").first.click();expect(p.locator(".bubble").first).to_be_visible()
 p.goto(URL+"/community/new");p.locator("input[type=file]").set_input_files({"name":"sample.png","mimeType":"image/png","buffer":png()})
 p.get_by_text("사진으로 AI 초안 작성").click()
 def ai(route):
  assert route.request.method=="POST" and "postType=COMMUNITY" in route.request.url and b'filename="sample.png"' in route.request.post_data_buffer
  reply(route,{"title":"도서관 안내","content":"동아리 친구들과 만나요."})
 p.route("**/api/ai/post-drafts?*",ai);p.get_by_role("button",name="첫 사진으로 초안 만들기").click()
 p.get_by_role("button",name="동의하고 생성",exact=True).click()
 expect(p.get_by_role("dialog",name="AI 초안 검토")).to_contain_text("도서관 안내")
 p.get_by_role("button",name="초안 적용",exact=True).click()
 expect(p.get_by_label("제목",exact=True)).to_have_value("도서관 안내")
 creates=[]
 def unavailable(route):
  if route.request.method=="POST":
   creates.append(route.request.url);reply(route,{"message":"합성 503"},503)
  else:route.continue_()
 p.route("**/community/posts/with-photos",unavailable)
 p.get_by_role("button",name="게시글 등록",exact=True).click()
 expect(p.get_by_text(re.compile("이미 등록됐을 수 있으니"))).to_be_visible()
 expect(p.get_by_role("button",name="게시글 등록",exact=True)).to_be_disabled();assert len(creates)==1
 print("PASS 오프라인 탐색·실제 크기의 사진·대화와 mock AI·응답 미확정 중복 등록 방지",flush=True)
 p.set_viewport_size({"width":390,"height":844});p.goto(URL+"/");p.get_by_role("button",name="메뉴 열기").click()
 expect(p.get_by_role("dialog",name="탐색 메뉴")).to_be_visible()
 p.keyboard.press("Shift+Tab");assert p.evaluate("document.activeElement.closest('#sidebar')!==null")
 p.keyboard.press("Escape");expect(p.get_by_role("button",name="메뉴 열기")).to_be_focused()
 p.get_by_role("navigation",name="빠른 이동").get_by_role("link",name="내 정보").click()
 expect(p.get_by_role("heading",name="마이페이지")).to_be_visible()
 p.go_back();expect(p.get_by_role("heading",name="홈",exact=True)).to_be_visible()
 assert not errors,errors
 print("PASS 390px 키보드 포커스·Escape·하단 탐색·뒤로가기, JS 오류 0",flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN","/usr/bin/chromium"),args=["--no-sandbox"])
 ctx=b.new_context(locale="ko-KR",viewport={"width":1440,"height":960})
 ctx.route("**/*",lambda r:r.continue_() if urlsplit(r.request.url).hostname in (None,"127.0.0.1","localhost") else r.abort())
 run(ctx.new_page());b.close()
