"""Run after npm run build:vercel. Real worker, loopback-only synthetic HTTP."""
from contextlib import suppress
import json
import os
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit

from isolated_web import DEMO, HEADERS, STATIC, button, expect, field, local_socket, sync_playwright

room = "/api/chat/rooms/1"
profile = "/api/users/me"
row = DEMO[room + "/messages"]["json"][0]
messages = [{**row, "id": 1, "content": "정정 전"}, {**row, "id": 2, "content": "삭제 전"},
            {**row, "id": 3, "kind": "PHOTO", "content": "private-photo",
             "photo": {"url": room + "/messages/3/photo", "private": "signed-secret"}}]
writes = []
denied = 0


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, obj, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        # Switching the network off can cancel an in-flight response.
        with suppress(BrokenPipeError, ConnectionResetError):
            self.wfile.write(json.dumps(obj).encode())

    def end_headers(self):
        for key, value in HEADERS.items():
            self.send_header(key, value)
        super().end_headers()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith(("/chats", "/login")) or path == "/":
            self.path = "/index.html"
        elif path == profile:
            account = self.headers["Authorization"][-1]
            return self.answer({**DEMO[path]["json"], "id": 101 if account == "a" else 102}, denied or 200)
        elif path == room + "/messages":
            return self.answer(messages if self.headers["Authorization"].endswith("a") else [])
        elif path.startswith(("/api/", "/auth/")):
            return self.answer(DEMO.get(self.path, {}).get("json", {}))
        super().do_GET()

    def do_POST(self):
        if self.path == "/auth/user/login":
            email = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["email"]
            return self.answer({"accessToken": "synthetic-token-" + email[0], "expiresIn": 3600})
        writes.append(self.path)
        self.answer({})

    do_PUT = do_DELETE = do_POST


def wait_until(page, expression):
    # Poll from the test process without requiring unsafe-eval in the app CSP.
    deadline = time.monotonic() + 12
    while not page.evaluate(expression):
        assert time.monotonic() < deadline, expression
        page.wait_for_timeout(100)


def login(page, account):
    page.goto(base + "/chats/1")
    field(page, "학교 이메일").fill(account + "@example.invalid")
    field(page, "비밀번호").fill("synthetic-password")
    button(page, "로그인").click()
    page.wait_for_selector(".composer")
    wait_until(page, "navigator.serviceWorker.controller !== null")


def duplicate(page):
    with page.expect_popup() as popup:
        page.evaluate("window.open('/chats/1'); void 0")
    return popup.value


def stored(page):
    return page.evaluate("JSON.stringify(localStorage)")


def offline(page):
    expect(page.locator(".offline-chats")).to_be_visible()
    expect(page.locator(".composer, .bubble, textarea")).to_have_count(0)


with ThreadingHTTPServer(("127.0.0.1", 0), lambda *args: Handler(*args, directory=STATIC)) as server, sync_playwright() as pw:
    base = "http://127.0.0.1:" + str(server.server_port)
    Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    context = browser.new_context(viewport={"width": 390, "height": 844})
    context.route_web_socket("**/*", local_socket)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(9000)
    login(page, "a")
    wait_until(page, "JSON.stringify(localStorage).includes('정정 전')")
    assert all(s not in stored(page) for s in ["synthetic-token", "private-photo", "signed-secret", "requestId", "photo/"])
    paths = page.evaluate("async () => (await (await caches.open((await caches.keys())[0])).keys()).map(r => new URL(r.url).pathname)")
    assert "/index.html" in paths and all(p in ["/index.html", "/brand/logo.webp"] or p.startswith("/assets/") for p in paths)
    context.set_offline(True)
    offline(page)
    before = list(writes)
    page.reload()
    offline(page)
    expect(page.get_by_text("정정 전", exact=True)).to_have_count(1)
    expect(page.get_by_text("사진은 온라인에서 볼 수 있어요.")).to_be_visible()
    page.get_by_text("← 저장한 대화방 목록").click()
    page.locator(".offline-chats a[href='/chats/1']").click()
    expect(page.get_by_text("삭제 전", exact=True)).to_be_visible()
    other = duplicate(page)
    offline(other)
    expect(other.get_by_text("삭제 전", exact=True)).to_be_visible()
    other.close()
    fresh = context.new_page()
    fresh.goto(base + "/chats/1")
    expect(field(fresh, "학교 이메일")).to_be_visible()
    assert "삭제 전" not in fresh.locator("body").inner_text()
    assert before == writes
    messages[:] = [{**row, "content": "정정 후", "revision": 1}] * 2
    context.set_offline(False)
    expect(page.locator(".bubble")).to_have_text(["정정 후"], timeout=12000)
    wait_until(page, "JSON.stringify(localStorage).includes('정정 후')")
    assert "삭제 전" not in stored(page) and "정정 전" not in stored(page)
    context.set_offline(True)
    offline(page)
    page.locator("summary").click()
    button(page, "저장한 채팅 지우기").click()
    expect(page.get_by_text("이 방에 저장된 메시지가 없어요.")).to_be_visible()
    assert "정정 후" not in stored(page)
    context.set_offline(False)
    wait_until(page, "JSON.stringify(localStorage).includes('정정 후')")
    login(fresh, "b")
    expect(field(page, "학교 이메일")).to_be_visible()
    assert "정정 후" not in stored(fresh)
    second = duplicate(fresh)
    second.wait_for_selector(".composer")
    context.set_offline(True)
    offline(second)
    button(second, "로그아웃").click()
    expect(field(fresh, "학교 이메일")).to_be_visible()
    context.set_offline(False)
    login(page, "a")
    wait_until(page, "JSON.stringify(localStorage).includes('정정 후')")
    denied = 403
    page.reload()
    expect(page.get_by_text("회원 정보를 불러오지 못했어요.")).to_be_visible()
    context.set_offline(True)
    page.reload()
    offline(page)
    assert "정정 후" not in stored(page)
    denied = 401
    context.set_offline(False)
    expect(field(page, "학교 이메일")).to_be_visible(timeout=12000)
    denied = 0
    login(page, "a")
    wait_until(page, "JSON.stringify(localStorage).includes('정정 후')")
    context.set_offline(True)
    offline(page)
    page.evaluate("""() => {
        const key = 'haazy.web.session.v1';
        const record = JSON.parse(sessionStorage.getItem(key));
        sessionStorage.setItem(key, JSON.stringify({...record, expiresAt: 1}));
    }""")
    page.reload()
    expect(field(page, "학교 이메일")).to_be_visible()
    assert "정정 후" not in stored(page)
    assert not errors, errors
    browser.close()
    server.shutdown()
    print("PASS offline chat")
