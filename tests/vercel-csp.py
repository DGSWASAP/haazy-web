"""Open the built Vercel app with its response headers in isolated Chromium.

Build with VITE_API_ORIGIN=https://synthetic-api.invalid npm run build:vercel
to verify that HTTP stays same-origin. Fixtures handle all API, GIS, and STOMP traffic.
"""

import json
import mimetypes
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".vercel" / "output"
DEMO = ROOT / "demo"
RECORDS = json.loads((DEMO / "responses.json").read_text())
BASE = "http://127.0.0.1:4390"
GOOGLE = "https://accounts.google.com"
SOCKET = "wss://haazy-aws.duckdns.org/ws"
ROOM = "/api/chat/rooms/1"
HEADER = "Content-Security-Policy"
CONFIG = json.loads((OUTPUT / "config.json").read_text())
POLICY = next(route for route in CONFIG["routes"] if HEADER in route.get("headers", {}))

MOCK_SDK = """
  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "https://accounts.google.com/gsi/style";
  document.head.append(stylesheet);
  fetch("https://accounts.google.com/gsi/status")
    .then(response => { document.documentElement.dataset.mockGisStatus = response.status; });
  let callback;
  window.google = { accounts: { id: {
    initialize(options) { callback = options.callback; },
    renderButton(node, options) {
      const frame = document.createElement("iframe");
      frame.title = "테스트 Google 버튼";
      frame.src = "https://accounts.google.com/gsi/button?state=" + encodeURIComponent(options.state);
      node.append(frame);
    }
  }}};
  window.addEventListener("message", event => {
    if (event.origin === "https://accounts.google.com" && event.data.type === "mock-gis")
      callback({ state: event.data.state, credential: "synthetic-gis" });
  });
"""


def run(browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    context.add_init_script("""
      window.cspViolations = [];
      document.addEventListener("securitypolicyviolation", event => {
        window.cspViolations.push({ directive: event.effectiveDirective, uri: event.blockedURI });
      });
    """)
    room = {**RECORDS[ROOM]["json"], "participants": ["호환 식별자 A", "호환 식별자 B"]}
    messages = list(RECORDS[ROOM + "/messages"]["json"])
    messages.extend((
        {**messages[0], "id": 7, "senderId": None, "senderNickname": None,
         "senderAvailable": False, "username": "이전 호환 값", "content": "식별되지 않은 메시지"},
        {**messages[0], "id": 8, "senderId": 103, "senderNickname": "탈퇴한 사용자",
         "senderAvailable": False, "content": "탈퇴 전 메시지"},
    ))
    unexpected, subscriptions, history_reads = [], {}, []
    socket = None

    def websocket(route):
        nonlocal socket
        socket = route
        subscriptions.clear()

        def frame(data):
            for chunk in data.strip().split("\0"):
                head = chunk.strip().split("\n\n", 1)[0].splitlines()
                if not head:
                    continue
                if head[0] in ("CONNECT", "STOMP"):
                    socket.send("CONNECTED\nversion:1.2\nheart-beat:0,0\n\n\0")
                if head[0] == "SUBSCRIBE":
                    values = dict(line.split(":", 1) for line in head[1:] if ":" in line)
                    subscriptions[values["destination"]] = values["id"]

        route.on_message(frame)

    def http(route):
        request = route.request
        url = urlsplit(request.url)
        key = url.path + ("?" + url.query if url.query else "")
        if request.url == GOOGLE + "/gsi/client":
            return route.fulfill(content_type="application/javascript", body=MOCK_SDK)
        if request.url == GOOGLE + "/gsi/style":
            return route.fulfill(content_type="text/css", body='iframe[title="테스트 Google 버튼"] { border: 2px solid black; }')
        if request.url == GOOGLE + "/gsi/status":
            return route.fulfill(status=200, json={}, headers={"Access-Control-Allow-Origin": BASE})
        if request.url.startswith(GOOGLE + "/gsi/button?"):
            state = json.dumps(parse_qs(url.query)["state"][0])
            return route.fulfill(content_type="text/html; charset=utf-8", body=f"""
              <button>Google 계정으로 계속</button>
              <script>
                document.querySelector('button').addEventListener('click', () =>
                  parent.postMessage({{type:'mock-gis', state:{state}}}, {json.dumps(BASE)}));
              </script>
            """)
        if not request.url.startswith(BASE + "/"):
            unexpected.append(request.url)
            return route.abort()
        if request.resource_type == "document":
            assert re.fullmatch(POLICY["src"], url.path)
            return route.fulfill(path=OUTPUT / "static" / "index.html", content_type="text/html",
                                 headers=POLICY["headers"])
        if url.path.startswith(("/assets/", "/brand/")):
            file = OUTPUT / "static" / url.path.lstrip("/")
            return route.fulfill(path=file, content_type=mimetypes.guess_type(file.name)[0])
        if key == "/auth/user/google-config":
            return route.fulfill(json={"clientId": "synthetic.apps.googleusercontent.com"})
        if key == "/auth/user/google-login":
            assert request.post_data_json == {"googleIdToken": "synthetic-gis"}
            return route.fulfill(json={"accessToken": "synthetic-session"})
        if key == ROOM:
            return route.fulfill(json=room)
        if key == ROOM + "/messages":
            if request.method == "POST":
                body = request.post_data_json
                assert body["content"] == "보내는 합성 메시지"
                messages.append({
                    **messages[0], "id": 30, "content": body["content"], "requestId": body["requestId"],
                })
                return route.fulfill(json=messages[-1])
            history_reads.append(1)
            return route.fulfill(json=messages)
        if key == ROOM + "/read" and request.method == "PUT":
            return route.fulfill(status=204)
        record = RECORDS.get(key)
        if record and "media" in record:
            return route.fulfill(path=DEMO / "media" / record["media"], content_type=record["type"])
        return route.fulfill(json=record["json"]) if record else route.fulfill(status=404, json={})

    context.route_web_socket(SOCKET, websocket)
    context.route("**/*", http)
    page = context.new_page()
    page.set_default_timeout(7000)
    response = page.goto(BASE + "/login")
    assert response.headers[HEADER.lower()] == POLICY["headers"][HEADER]
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    page.wait_for_function("document.querySelector('.authheart').naturalWidth > 0")
    page.wait_for_function("document.fonts.status === 'loaded'")
    assert page.evaluate("async () => (await document.fonts.load('20px Archivo')).length === 1")
    frame = page.locator('iframe[title="테스트 Google 버튼"]')
    expect(frame).to_have_css("border-top-width", "2px")
    page.wait_for_function("document.documentElement.dataset.mockGisStatus === '200'")
    page.frame_locator('iframe[title="테스트 Google 버튼"]').get_by_role("button", name="Google 계정으로 계속").click()
    expect(page.locator(".showcase .offer").first).to_be_visible()
    assert page.evaluate("cspViolations") == []

    response = page.goto(BASE + "/chats/1")
    assert response.headers[HEADER.lower()] == POLICY["headers"][HEADER]
    expect(page.get_by_text("실시간 연결", exact=True)).to_be_visible()
    expect(page.locator(".msg.mine").filter(has_text=messages[0]["content"])).to_be_visible()
    unknown = page.locator(".msg:not(.mine)").filter(has_text="식별되지 않은 메시지")
    expect(unknown.get_by_text("발신자 정보 없음", exact=True)).to_be_visible()
    expect(page.get_by_text("이전 호환 값", exact=True)).to_have_count(0)
    deleted = page.locator(".msg:not(.mine)").filter(has_text="탈퇴 전 메시지")
    expect(deleted.get_by_text("탈퇴한 사용자", exact=True)).to_be_visible()
    photo = page.get_by_role("img", name="채팅 사진").first
    expect(photo).to_be_visible()
    assert photo.evaluate("(image) => image.naturalWidth > 0 && image.src.startsWith('blob:')")
    assert page.evaluate("document.documentElement.style.getPropertyValue('--chat-view').endsWith('px')")
    # Initial read and post-subscription catch-up have finished. A receipt needs neither.
    topic = "/topic/chat.1"
    receipt = topic + ".reads"
    before = len(history_reads)
    socket.send(f"MESSAGE\ndestination:{receipt}\nsubscription:{subscriptions[receipt]}\nmessage-id:19\n\n"
                + json.dumps({"chatRoomId": 1, "readerId": 102, "lastReadMessageId": 8}) + "\0")
    page.wait_for_timeout(200)
    assert len(history_reads) == before
    page.evaluate("""() => {
        Object.defineProperty(document, "hidden", {value: true, configurable: true});
        document.dispatchEvent(new Event("visibilitychange"));
    }""")
    page.wait_for_timeout(100)
    assert len(history_reads) == before
    with page.expect_response(BASE + ROOM + "/messages"):
        page.evaluate("""() => {
            delete document.hidden;
            document.dispatchEvent(new Event("visibilitychange"));
        }""")
    incoming = {**messages[0], "id": 20, "senderId": 102, "senderNickname": "다온", "content": "받는 합성 메시지"}
    messages.append(incoming)
    socket.send(f"MESSAGE\ndestination:{topic}\nsubscription:{subscriptions[topic]}\nmessage-id:20\n\n"
                + json.dumps(incoming) + "\0")
    received = page.locator(".msg:not(.mine)").filter(has_text="받는 합성 메시지")
    expect(received.get_by_text("다온", exact=True)).to_be_visible()
    assert len(history_reads) == before + 2

    page.get_by_label("메시지", exact=True).fill("보내는 합성 메시지")
    page.get_by_role("button", name="메시지 보내기").click()
    expect(page.locator(".msg.mine").get_by_text("보내는 합성 메시지")).to_be_visible()
    page.get_by_role("link", name="대화방 정보").click()
    expect(page.get_by_role("heading", name="대화방 정보")).to_be_visible()
    panel = page.locator(".panel.article")
    for member in room["members"]:
        link = panel.locator(f'a[href="/members/{member["id"]}"]')
        expect(link).to_contain_text(member["nickname"])
    for identifier in room["participants"]:
        expect(panel.get_by_text(identifier, exact=True)).to_have_count(0)

    # Older room responses can contain only compatibility identifiers.
    room.pop("members")
    room.pop("participantIds", None)
    page.reload()
    expect(panel.get_by_text("참여자 2명 · 닉네임 정보 없음", exact=True)).to_be_visible()
    for identifier in room["participants"]:
        expect(panel.get_by_text(identifier, exact=True)).to_have_count(0)
    expect(panel.get_by_role("button", name="채팅방 나가기")).to_be_enabled()
    page.go_back()
    expect(page.get_by_text("보내는 합성 메시지", exact=True)).to_be_visible()
    assert page.evaluate("cspViolations") == []
    assert unexpected == []
    context.close()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
    run(browser)
    browser.close()
    print("PASS production CSP header, Google script/frame/style/connect, CSS/font/images, chat REST/STOMP, and route history")
