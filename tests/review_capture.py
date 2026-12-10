"""Capture four routes with identical snapshot data, using a loopback preview."""
import os
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
args = argparse.ArgumentParser()
args.add_argument("stage", choices=["before", "after"])
args.add_argument("--port", type=int, default=4173)
opt = args.parse_args()
out = root/"review"/"round2"/opt.stage
out.mkdir(parents=True, exist_ok=True)
base = f"http://127.0.0.1:{opt.port}"
data = json.loads((root/"demo/responses.json").read_text())
room = data["/api/chat/rooms/my/page?page=0&size=20"]["json"]["content"][0]["id"]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"), args=["--no-sandbox"])
    for width,height in [(1440,960),(390,844),(320,568)]:
        p = browser.new_page(viewport={"width":width,"height":height},locale="ko-KR",reduced_motion="reduce")
        p.goto(base+"/login", wait_until="networkidle")
        assert p.locator('meta[name="haazy-fixture"]').count() == 1, "휴대용 합성 미리보기가 필요합니다."
        p.screenshot(path=out/f"login-{width}.png")
        p.get_by_label("학교 이메일").fill("demo@dgsw.hs.kr")
        p.get_by_label("비밀번호",exact=True).fill("demo-only")
        p.get_by_role("button",name="로그인",exact=True).click()
        expect(p.locator(".showcase .offer").first).to_be_visible()
        for path,name,selector in [("/","home",".offer"),("/explore","explore",".boardtiles .offer"),(f"/chats/{room}","chat",".bubble")]:
            p.goto(base+path,wait_until="networkidle")
            expect(p.locator(selector).first).to_be_visible()
            p.screenshot(path=out/f"{name}-{width}.png")
        p.close()
    browser.close()
