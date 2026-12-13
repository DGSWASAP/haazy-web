"""Run after npm run build:vercel. Chromium receives the generated CSP header.

Only synthetic responses are used, including the Google button's two render stages.
"""

import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

OUTPUT = Path(__file__).resolve().parents[1] / ".vercel" / "output"
BASE = "http://127.0.0.1:4390"
GOOGLE = "https://accounts.google.com"
HEADER = "Content-Security-Policy"
LOGIN_REQUEST = BASE + "/auth/user/google-login"

MOCK_SDK = """
  let callback;
  google = { accounts: { id: {
    initialize(options) { callback = options.callback; },
    renderButton(node, { state, width }) {
      const wrapper = document.createElement('div');
      const preview = document.createElement('div');
      const label = document.createElement('div');
      label.setAttribute('role', 'button');
      label.textContent = 'Google 계정으로 계속';
      preview.id = 'gis-preview';
      preview.append(label);
      window.mockLogo = new Image();
      mockLogo.src = 'data:image/svg+xml,' + encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><defs>' +
        '<linearGradient id="g"><stop stop-color="blue"/></linearGradient></defs>' +
        '<rect width="16" height="16" fill="url(#g)"/></svg>');
      mockLogo.width = 240;
      mockLogo.height = 240;
      preview.prepend(mockLogo);
      const frame = document.createElement('iframe');
      frame.title = '모의 Google 계정 선택';
      frame.setAttribute('frameborder', '0');
      frame.addEventListener('load', () => {
        // Reproduce the inline style restriction separately from the logo CSP.
        preview.setAttribute('style', 'display: none');
        frame.setAttribute('style', `width: ${width}px; height: 44px`);
        // The production frame has 10px gutters and a negative inline margin.
        if (gutter) {
          frame.style.width = (Number(width) + 2 * gutter) + 'px';
          frame.style.marginInline = -gutter + 'px';
        }
      });
      frame.src = 'https://accounts.google.com/gsi/button?state=' + encodeURIComponent(state) + '&width=' + width;
      wrapper.append(preview, frame);
      node.append(wrapper);
    }
  }}};
  window.addEventListener('message', event => {
    if (event.origin === 'https://accounts.google.com' && event.data.type === 'mock-gis')
      callback({ state: event.data.state, credential: 'synthetic-gis' });
  });
"""


def probe(browser, width, height, output=OUTPUT, override_csp=None, click=False, gutter=10):
    config = json.loads((output / "config.json").read_text())
    headers = next(route["headers"].copy() for route in config["routes"] if HEADER in route.get("headers", {}))
    if override_csp:
        headers[HEADER] = override_csp(headers[HEADER])
    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
    context.add_init_script("""
      window.policyViolations = [];
      document.addEventListener('securitypolicyviolation', event => {
        policyViolations.push(event.effectiveDirective);
      });
    """)
    frames, unexpected = [], []

    def respond(route):
        request = route.request
        url = urlsplit(request.url)
        if request.url == GOOGLE + "/gsi/client":
            return route.fulfill(content_type="application/javascript", body=f"const gutter = {gutter};" + MOCK_SDK)
        if request.url.startswith(GOOGLE + "/gsi/button?"):
            frames.append(route)
            return
        if request.url == BASE + "/login":
            return route.fulfill(path=output / "static/index.html", content_type="text/html", headers=headers)
        if request.url == BASE + "/auth/user/google-config":
            return route.fulfill(json={"clientId": "synthetic.apps.googleusercontent.com"})
        if request.url == BASE + "/api/info/public":
            return route.fulfill(json={
                key: {"status": "CONFIGURED", "url": f"https://docs.example.test/{key}"}
                for key in ("terms", "privacy")
            })
        if request.url == LOGIN_REQUEST:
            return route.fulfill(status=400, json={"message": "모의 인증 응답"})
        if request.url.startswith((BASE + "/assets/", BASE + "/brand/")):
            file = output / "static" / url.path.lstrip("/")
            return route.fulfill(path=file, content_type=mimetypes.guess_type(file.name)[0])
        unexpected.append(request.url)
        return route.abort()

    context.route("**/*", respond)
    page = context.new_page()
    page.set_default_timeout(7000)
    with page.expect_request(lambda request: request.url.startswith(GOOGLE + "/gsi/button?")):
        response = page.goto(BASE + "/login", wait_until="domcontentloaded")
    assert response.headers[HEADER.lower()] == headers[HEADER]
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    expect(page.locator('meta[name="referrer"]')).to_have_attribute("content", "strict-origin-when-cross-origin")
    preview = page.locator("#gis-preview")
    expect(preview).to_be_hidden()
    expect(page.get_by_role("status")).to_have_text("Google 로그인 준비 중…")
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    expect(page.get_by_role("button", name="로그인", exact=True)).to_be_enabled()

    route = frames.pop()
    assert route.request.headers.get("referer") == BASE + "/"
    query = parse_qs(urlsplit(route.request.url).query)
    state = json.dumps(query["state"][0])
    requested_width = int(query["width"][0])
    button_width = f"{requested_width}px" if gutter else "100%"
    route.fulfill(content_type="text/html; charset=utf-8", body=f"""
      <style>
        body {{ margin: 2px {gutter}px }}
        button {{ width: {button_width}; height: 40px; box-sizing: border-box; border-radius: 20px }}
      </style>
      <button>Google 계정으로 계속</button>
      <script>
        document.querySelector('button').addEventListener('click', () =>
          parent.postMessage({{type:'mock-gis', state:{state}}}, {json.dumps(BASE)}));
      </script>
    """)
    frame = page.locator('iframe[title="모의 Google 계정 선택"]')
    button = frame.content_frame.get_by_role("button", name="Google 계정으로 계속")
    expect(page.locator(".google-signin-mount iframe")).to_have_count(1)
    expect(button).to_be_visible()
    page.wait_for_function("mockLogo.complete && policyViolations.includes('style-src-attr')")
    if click:
        expect(preview).to_be_hidden()
        expect(button).to_be_in_viewport()
        with page.expect_request(LOGIN_REQUEST) as request:
            button.click()
        assert request.value.method == "POST"
        assert request.value.post_data_json == {"googleIdToken": "synthetic-gis"}
        expect(page.get_by_role("alert")).to_be_visible()

    box = frame.bounding_box()
    form = page.locator(".authform").bounding_box()
    pill = button.bounding_box()
    def right(rect):
        return rect["x"] + rect["width"]
    legal = page.get_by_role("link", name="이용약관 · 개인정보처리방침")
    legal.scroll_into_view_if_needed()
    assert legal.get_attribute("href") == "/guides"
    for label in ("이용약관", "개인정보처리방침"):
        assert legal.get_by_text(label, exact=True).evaluate("""span => {
          const r = span.getBoundingClientRect();
          return document.elementFromPoint(r.x + r.width/2, r.y + r.height/2) === span;
        }""")
    assert legal.evaluate("""link => {
      const [terms, privacy] = link.querySelectorAll('span');
      const left = terms.getBoundingClientRect(), right = privacy.getBoundingClientRect();
      const y = left.y + left.height/2;
      return [left.left - 2, (left.right + right.left)/2, right.right + 2].every(
        x => !document.elementFromPoint(x, y)?.closest('a'));
    }""")
    # The outer CSS box may be fractional (e.g. 307.8px), while the frame's
    # viewport is an integer. Check clipping inside that viewport.
    fits_viewport = button.evaluate("""el => {
      const rect = el.getBoundingClientRect();
      return rect.left >= 0 && rect.right <= innerWidth && rect.top >= 0 && rect.bottom <= innerHeight;
    }""")
    if not gutter:
        assert form["x"] <= box["x"] and right(box) <= right(form)
    observations = {
        "duplicate": preview.is_visible(),
        "logo_width": page.evaluate("mockLogo.naturalWidth"),
        "violations": sorted(set(page.evaluate("policyViolations"))),
        "frame_size": (box["width"], box["height"]),
        "button_fits_frame": fits_viewport,
        "button_fits_form": abs(form["x"] - pill["x"]) < 1 and abs(right(form) - right(pill)) < 1,
        "page_overflow": page.evaluate("document.documentElement.scrollWidth > innerWidth"),
    }
    page.get_by_role("link", name="회원가입", exact=True).focus()
    page.keyboard.press("Tab")
    expect(legal).to_be_focused()
    page.keyboard.press("Enter")
    expect(page).to_have_url(BASE + "/guides")
    for key, label in [("terms", "이용약관"), ("privacy", "개인정보처리방침")]:
        document_link = page.locator(".row").filter(has_text=label).get_by_role("link")
        expect(document_link).to_have_attribute("href", f"https://docs.example.test/{key}")
    assert not frames
    assert not unexpected
    context.close()
    return observations


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
        for width, height in ((320, 568), (390, 844), (550, 800), (768, 800), (1024, 800), (1440, 960)):
            for gutter in (0, 10):
                observed = probe(browser, width, height, click=True, gutter=gutter)
                assert observed["logo_width"] == 16, observed
                assert observed["violations"] == ["style-src-attr"], observed
                assert observed["frame_size"][1] == 44, observed
                assert observed["button_fits_frame"] and observed["button_fits_form"], observed
                assert not observed["page_overflow"], observed
                print(f"PASS {width}px gutter={gutter}: {observed}", flush=True)
        browser.close()
