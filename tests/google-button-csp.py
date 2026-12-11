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
      });
      frame.src = 'https://accounts.google.com/gsi/button?state=' + encodeURIComponent(state);
      wrapper.append(preview, frame);
      node.append(wrapper);
    }
  }}};
  window.addEventListener('message', event => {
    if (event.origin === 'https://accounts.google.com' && event.data.type === 'mock-gis')
      callback({ state: event.data.state, credential: 'synthetic-gis' });
  });
"""


def probe(browser, width, height, output=OUTPUT, override_csp=None, click=False):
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
            return route.fulfill(content_type="application/javascript", body=MOCK_SDK)
        if request.url.startswith(GOOGLE + "/gsi/button?"):
            frames.append(route)
            return
        if request.url == BASE + "/login":
            return route.fulfill(path=output / "static/index.html", content_type="text/html", headers=headers)
        if request.url == BASE + "/auth/user/google-config":
            return route.fulfill(json={"clientId": "synthetic.apps.googleusercontent.com"})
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
    preview = page.locator("#gis-preview")
    expect(preview).to_be_hidden()
    expect(page.get_by_role("status")).to_have_text("Google 로그인 준비 중…")
    expect(page.get_by_label("학교 이메일")).to_be_visible()
    expect(page.get_by_role("button", name="로그인", exact=True)).to_be_enabled()

    route = frames.pop()
    state = json.dumps(parse_qs(urlsplit(route.request.url).query)["state"][0])
    route.fulfill(content_type="text/html; charset=utf-8", body=f"""
      <button>Google 계정으로 계속</button>
      <script>
        document.querySelector('button').addEventListener('click', () =>
          parent.postMessage({{type:'mock-gis', state:{state}}}, {json.dumps(BASE)}));
      </script>
    """)
    frame = page.locator('iframe[title="모의 Google 계정 선택"]')
    button = frame.content_frame.get_by_role("button", name="Google 계정으로 계속")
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
    observations = {
        "duplicate": preview.is_visible(),
        "logo_width": page.evaluate("mockLogo.naturalWidth"),
        "violations": sorted(set(page.evaluate("policyViolations"))),
        "frame_size": (box["width"], box["height"]),
        "frame_fits_form": form["x"] <= box["x"] and box["x"] + box["width"] <= form["x"] + form["width"],
        "page_overflow": page.evaluate("document.documentElement.scrollWidth > innerWidth"),
    }
    assert not frames
    assert not unexpected
    context.close()
    return observations


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN", "/usr/bin/chromium"))
        for width, height in ((320, 568), (390, 844), (768, 800), (1440, 960)):
            observed = probe(browser, width, height, click=True)
            assert observed["logo_width"] == 16, observed
            assert observed["violations"] == ["style-src-attr"], observed
            assert observed["frame_size"][1] == 44, observed
            assert observed["frame_fits_form"] and not observed["page_overflow"], observed
            print(f"PASS {width}px: {observed}", flush=True)
        browser.close()
