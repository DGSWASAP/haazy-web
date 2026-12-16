"""Serve the local Vercel build and synthetic responses in Chromium, without a listener."""
import json
import mimetypes
import os
import secrets
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".vercel/output"
STATIC = OUTPUT / "static"
DEMO = json.loads((ROOT / "demo/responses.json").read_text())
HEADERS = json.loads((OUTPUT / "config.json").read_text())["routes"][0]["headers"]
BASE = "http://127.0.0.1:4491"
PROFILE = "/api/users/me"


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def field(page, name):
    return page.get_by_label(name, exact=True)


def login(page, path):
    page.goto(BASE + path)
    field(page, "학교 이메일").fill("web-test@example.invalid")
    field(page, "비밀번호").fill(secrets.token_hex(12))
    button(page, "로그인").click()


def local_socket(socket):
    def reply(frame):
        if frame.startswith(("STOMP", "CONNECT")):
            socket.send("CONNECTED\nversion:1.2\nheart-beat:0,0\n\n\0")
    socket.on_message(reply)


def run(*scenarios, admin=False):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
        for width, height in [(320, 568), (390, 844), (1440, 900)]:
            for case in scenarios:
                context = browser.new_context(
                    locale="ko-KR", viewport={"width": width, "height": height},
                    service_workers="block", has_touch=width < 700, is_mobile=width < 700,
                )
                page = context.new_page()
                unexpected = []
                page.on("pageerror", lambda err: unexpected.append(type(err).__name__))
                handlers = {
                    ("POST", "/auth/user/login"): lambda r: r.fulfill(json={
                        "accessToken": secrets.token_hex(16), "expiresIn": 3600,
                    }),
                    ("GET", PROFILE): lambda r: r.fulfill(json={
                        **DEMO[PROFILE]["json"], "grade": "ADMIN" if admin else "BRONZE",
                    }),
                    ("GET", "/auth/user/google-config"): lambda r: r.fulfill(json={}),
                }

                def respond(route):
                    req = route.request
                    url = urlsplit(req.url)
                    if not req.url.startswith(BASE + "/"):
                        unexpected.append("external request")
                        return route.abort()
                    if handler := handlers.get((req.method, url.path)):
                        return handler(route)
                    if req.resource_type == "document":
                        return route.fulfill(path=STATIC / "index.html", headers=HEADERS, content_type="text/html")
                    if url.path == "/version.json" or url.path.startswith(("/brand/", "/assets/")):
                        asset = (STATIC / url.path.lstrip("/")).resolve()
                        assert STATIC in asset.parents
                        return route.fulfill(path=asset, content_type=mimetypes.guess_type(url.path)[0])
                    query = urlencode(sorted(parse_qsl(url.query)))
                    record = DEMO.get(url.path + ("?" + query if query else ""))
                    if record and req.method == "GET":
                        if "media" in record:
                            return route.fulfill(path=ROOT / "demo/media" / Path(record["media"]).name, content_type=record["type"])
                        return route.fulfill(json=record["json"])
                    unexpected.append(req.method + " without fixture")
                    return route.fulfill(status=404, json={})

                context.route("**/*", respond)
                context.route_web_socket("**/*", local_socket)
                try:
                    case(page, handlers)
                    expect(page.locator("body")).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    assert not unexpected, unexpected
                    print("PASS", width, case.__name__, flush=True)
                finally:
                    context.close()
        browser.close()
