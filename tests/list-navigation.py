"""Compare real soft navigations through the isolated connected-mode listener."""
import argparse, asyncio, json, os, re, time
from collections import Counter
from urllib.parse import urlsplit, quote
from playwright.async_api import async_playwright, expect, Error
from isolated_ui import require_test_listener

BASE="http://127.0.0.1:3000"
parser=argparse.ArgumentParser()
parser.add_argument("--baseline",action="store_true")
baseline=parser.parse_args().baseline
require_test_listener(BASE)

async def main():
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN","/usr/bin/chromium"),args=["--no-sandbox"])
        ctx=await browser.new_context(locale="ko-KR",viewport={"width":1440,"height":960})
        page=await ctx.new_page()
        calls=Counter()
        reads=Counter()
        altered={}
        waits={}
        page_sample=False
        target="/community/posts?page=0&size=12"
        async def gate(route):
            url=urlsplit(route.request.url)
            if url.netloc!="127.0.0.1:3000": return await route.abort()
            key=url.path+("?"+url.query if url.query else "")
            if route.request.method=="GET": reads[url.path]+=1
            if route.request.method!="GET" or url.path not in ["/community/posts","/api/errands","/lost/items","/api/notices"]:
                return await route.continue_()
            calls[key]+=1
            status,title=altered.get(key,(200,None))
            wait=waits.get(key)
            try:
                response=await route.fetch()
                if wait:
                    started,release=wait
                    started.set(); await release.wait()
                await asyncio.sleep(.8)
                if status!=200: await route.fulfill(status=status,json={"message":"합성 조회 오류"})
                elif page_sample and url.path=="/community/posts" and "size=12" in key:
                    row=sample_post.copy()
                    if "page=0" in key:
                        await route.fulfill(response=response,json=[dict(row,id=row["id"]+i,title="합성 페이지 1 · "+str(i)) for i in range(12)])
                    else:
                        await route.fulfill(response=response,json=[dict(row,title="합성 페이지 2")])
                elif title:
                    body=await response.json()
                    if "keyword=" in key: body["content"][0]["title"]=title
                    else:body[0]["title"]=title
                    await route.fulfill(response=response,json=body)
                else:await route.fulfill(response=response)
            except Error as error:
                # The browser cancels the intercepted request on departure.
                if not page.is_closed() and not any(word in str(error).lower() for word in ("abort","closed","invalid interception","disposed")):raise
        await page.route("**/*",gate)
        async def login(email):
            await page.get_by_label("학교 이메일").fill(email+"@dgsw.hs.kr")
            await page.get_by_label("비밀번호",exact=True).fill("demo-only")
            await page.get_by_role("button",name="로그인",exact=True).click()
            await expect(page.locator(".showcase .offer").first).to_be_visible()
        async def nav(url):
            await page.locator(f'.sidebar a[href="{url}"]').first.click()
        async def measure(action,selector):
            await page.evaluate("""selector=>{window.paintDelay=null;const start=()=>{const t=performance.now();const o=new MutationObserver(()=>{if(document.querySelector(selector)){window.paintDelay=Math.round(performance.now()-t);o.disconnect()}});o.observe(document.getElementById('main').parentElement,{subtree:true,childList:true})};window.addEventListener('popstate',start,{once:true})}""",selector)
            await action()
            await page.wait_for_function("window.paintDelay!==null")
            return await page.evaluate("window.paintDelay")
        await page.goto(BASE+"/login"); await login("demo")
        home="/api/errands?page=0&size=20"
        await nav("/chats"); hc=calls[home]; point_reads=reads["/api/points/me/summary"]
        fastHome=await measure(lambda:nav("/"),".showcase .offer")
        await page.wait_for_timeout(80)
        homeReads=calls[home]-hc
        assert reads["/api/points/me/summary"]>point_reads, "points must remain uncached"
        cold=await measure(lambda:nav("/community"),".communitylist .postrow")
        await page.locator(".communitylist .postrow").first.click()
        count=calls[target]
        revisit=await measure(lambda:page.go_back(),".communitylist .postrow")
        await page.wait_for_timeout(80)
        hotReads=calls[target]-count
        print(json.dumps({"baseline":baseline,"first_board_ms":cold,"back_board_ms":revisit,"back_board_requests":hotReads,"back_home_ms":fastHome,"back_home_errand_requests":homeReads}),flush=True)
        assert cold>=760
        if baseline:
            assert revisit>=760 and fastHome>=760 and hotReads==homeReads==1
        else:
            assert revisit<500 and fastHome<500 and hotReads==homeReads==0
            heading=lambda title:page.locator(".communitylist").get_by_role("heading",name=title,exact=True)
            button=lambda name:page.get_by_role("button",name=name,exact=True)
            original=await page.locator(".communitylist h3").first.inner_text()
            async def stale_return():
                await nav("/chats");await page.wait_for_timeout(3100)
                await nav("/community")
            altered[target]=(200,"합성 최신 제목")
            await stale_return()
            await expect(heading(original)).to_be_visible(timeout=450)
            await expect(heading("합성 최신 제목")).to_be_visible()
            altered[target]=(503,None)
            await stale_return()
            await expect(heading("합성 최신 제목")).to_be_visible(timeout=450)
            await expect(page.get_by_text("최신 목록을 불러오지 못했어요.")).to_be_visible()
            altered.pop(target);await button("다시 시도").click()
            await expect(heading(original)).to_be_visible()
            print("PASS 이전 목록 먼저 표시·재검증 교체·503 유지 및 재시도",flush=True)

            await nav("/chats");await page.wait_for_timeout(3100)
            started,release=asyncio.Event(),asyncio.Event();waits[target]=(started,release)
            altered[target]=(200,"무효화된 제목")
            await nav("/community");await asyncio.wait_for(started.wait(),5)
            await page.locator('main a[href="/community/new"]').click()
            title="목록 회귀 "+str(time.time_ns())[-10:]
            await page.get_by_label("제목",exact=True).fill(title)
            await page.get_by_label("내용",exact=True).fill("격리 테스트 글")
            waits.pop(target);altered.pop(target)
            await button("게시글 등록").click()
            await expect(page.get_by_role("heading",name=title,exact=True)).to_be_visible()
            await nav("/community");await expect(heading(title)).to_be_visible()
            release.set();await page.wait_for_timeout(850)
            await expect(heading("무효화된 제목")).to_have_count(0)
            await heading(title).click()
            await page.get_by_role("link",name="수정",exact=True).click()
            await page.get_by_label("제목",exact=True).fill(title+" 수정")
            await button("수정 저장").click()
            await expect(page.get_by_role("heading",name=title+" 수정",exact=True)).to_be_visible()
            await nav("/community");await expect(heading(title+" 수정")).to_be_visible()
            await heading(title+" 수정").click()
            page.once("dialog",lambda dialog:dialog.accept())
            await button("삭제").click()
            await expect(page.locator(".communitylist")).to_be_visible()
            await expect(heading(title+" 수정")).to_have_count(0)
            print("PASS 실제 게시글 작성·수정·삭제 후 목록 갱신 및 이전 응답 무시",flush=True)

            await nav("/errands");await expect(page.locator(".boardtiles .offer").first).to_be_visible()
            search=page.locator("main .search input")
            async def set_filter(value):
                await search.fill(value)
                await expect(page.locator("main .state[role=status]")).to_be_visible(timeout=450)
            slowkey="/api/errands?keyword="+quote("도서관")+"&page=0&size=12"
            started,release=asyncio.Event(),asyncio.Event();waits[slowkey]=(started,release)
            await set_filter("도서관");await asyncio.wait_for(started.wait(),5)
            await set_filter("포스터");await expect(page.locator(".boardtiles .offer").first).to_be_visible()
            filtered=await page.locator(".boardtiles h3").all_text_contents()
            waits.pop(slowkey);release.set();await page.wait_for_timeout(850)
            assert await page.locator(".boardtiles h3").all_text_contents()==filtered
            await page.locator(".boardtiles .offer").first.click();await page.go_back()
            await expect(search).to_have_value("포스터")
            assert await page.locator(".boardtiles h3").all_text_contents()==filtered
            await search.fill("데이터없는검색어")
            await expect(page.get_by_text("아직 등록된 항목이 없어요.")).to_be_visible()
            print("PASS 새 서버 필터 로딩·역순 응답·뒤로가기 검색 복구·빈 목록",flush=True)

            # Make a visible errand through the same editor used in normal connected mode.
            await nav("/explore")
            await expect(page.locator(".boardtiles .offer").first).to_be_visible()
            await nav("/errands")
            await page.locator('main a[href="/errands/new"]').click()
            errand="목록 갱신 "+str(time.time_ns())[-9:]
            await page.get_by_label("제목",exact=True).fill(errand)
            await page.get_by_label("내용",exact=True).fill("합성 심부름")
            await page.get_by_label("보상 포인트").fill("100")
            await page.get_by_label("장소",exact=True).fill("도서관")
            await button("게시글 등록").click()
            await expect(page.get_by_role("heading",name=errand,exact=True)).to_be_visible()
            for path in ["/", "/explore", "/errands"]:
                await nav(path)
                await expect(page.locator("main").get_by_role("heading",name=errand,exact=True).first).to_be_visible()
            await page.locator(".boardtiles").get_by_role("heading",name=errand,exact=True).click()
            page.once("dialog",lambda dialog:dialog.accept());await button("삭제").click()
            await expect(page.locator(".boardtiles .offer").first).to_be_visible()
            for path,selector in [("/errands",".boardtiles .offer"),("/explore",".boardtiles .offer"),("/",".showcase .offer")]:
                await nav(path);await expect(page.locator(selector).first).to_be_visible()
                await expect(page.locator("main").get_by_role("heading",name=errand,exact=True)).to_have_count(0)
            print("PASS 심부름 작성·삭제 후 홈·전체보기·게시판 일치",flush=True)

            # Two controlled pages, using a real detail id for the second page's link.
            from pathlib import Path
            sample_post=json.loads((Path(__file__).resolve().parents[1]/"demo/responses.json").read_text())[target]["json"][0]
            # The current Spring fixture may not contain that snapshot id. Pick the actual link id.
            await nav("/community")
            actual=page.locator(".communitylist .postrow").first
            await expect(actual).to_be_visible()
            sample_post["id"]=int((await actual.get_attribute("href")).rsplit("/",1)[-1])
            page_sample=True;await stale_return()
            await expect(heading("합성 페이지 1 · 0")).to_be_visible()
            await button("다음").click()
            await expect(page.locator("main .state[role=status]")).to_be_visible(timeout=450)
            await expect(heading("합성 페이지 2")).to_be_visible()
            await heading("합성 페이지 2").click()
            n=calls["/community/posts?page=1&size=12"]
            await page.go_back();await expect(heading("합성 페이지 2")).to_be_visible(timeout=450)
            assert calls["/community/posts?page=1&size=12"]==n
            page_sample=False
            print("PASS 서로 다른 페이지·브라우저 뒤로가기 및 미사용 페이지 캐시 분리",flush=True)

            altered[target]=(403,None)
            await stale_return();await expect(page.get_by_role("alert")).to_be_visible()
            await expect(page.locator(".communitylist")).to_have_count(0)
            altered.pop(target);await button("다시 시도").click();await expect(page.locator(".communitylist")).to_be_visible()
            altered[target]=(200,"이전 계정 전용 표본");await stale_return();await expect(heading("이전 계정 전용 표본")).to_be_visible()
            await nav("/chats");await page.wait_for_timeout(3100)
            started,release=asyncio.Event(),asyncio.Event();waits[target]=(started,release)
            await nav("/community");await asyncio.wait_for(started.wait(),5)
            await button("로그아웃").click();await expect(page.get_by_label("학교 이메일")).to_be_visible()
            waits.pop(target);altered[target]=(200,"새 계정 표본")
            await login("classmate");await nav("/community")
            await expect(page.locator("main .state[role=status]")).to_be_visible(timeout=450)
            await expect(heading("이전 계정 전용 표본")).to_have_count(0)
            await expect(heading("새 계정 표본")).to_be_visible()
            release.set();await page.wait_for_timeout(850)
            await expect(heading("새 계정 표본")).to_be_visible()
            altered[target]=(401,None);await stale_return()
            await expect(page.get_by_label("학교 이메일")).to_be_visible()
            await expect(page.locator(".communitylist")).to_have_count(0)
            print("PASS 403 제거·401 세션 종료·실제 계정 전환 및 이전 비행 응답 폐기",flush=True)
        await browser.close()

asyncio.run(main())
