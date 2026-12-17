"""Device shares are browser-local stubs. Nothing is sent or copied outside the fixture."""
from isolated_web import BASE, DEMO, button, expect, field, login, run

DEVICE = "기기로 공유"
COPY = "웹 링크 복사"
SOURCE = "?from=fixture#section"


def setup(page, handlers, path="/community/6", available=True):
    handlers["GET", "/api/chat/rooms/my"] = lambda r: r.fulfill(json=[])
    login(page, path + SOURCE)
    expect(button(page, "공유")).to_be_visible()
    page.evaluate("""available => {
      window.calls = [];
      window.copies = [];
      Object.defineProperty(navigator, "share", {value: available ? async data => {
        calls.push({ ...data, activated: navigator.userActivation.isActive });
        return new Promise((resolve, reject) => {
          window.finishShare = name => name ? reject(new DOMException("fixture", name)) : resolve();
        })
      } : undefined});
      Object.defineProperty(navigator, "clipboard", { configurable: true,
        value: { writeText: async text => { copies.push(text) } }
      });
    }""", available)
    button(page, "공유").press("Enter")
    expect(button(page, COPY)).to_be_visible()
    assert page.evaluate("!calls.length && !copies.length")
    return button(page, DEVICE)


def supported(path, api):
    def scenario(page, handlers):
        share = setup(page, handlers, path)
        share.press("Enter")
        expect(share).to_be_disabled()
        assert page.evaluate("calls") == [{
            "title": DEMO[api]["json"]["title"], "url": BASE + path, "activated": True,
        }]
        page.evaluate("finishShare()")
        expect(share).to_be_enabled()
        expect(page.locator(".share [role=alert]")).to_have_count(0)
        assert page.evaluate("copies.length") == 0
        expect(page).to_have_url(BASE + path + SOURCE)
    scenario.__name__ = "share_" + path.split("/")[1]
    return scenario


def unavailable(page, handlers):
    share = setup(page, handlers, available=False)
    expect(share).to_have_count(0)
    button(page, COPY).press("Enter")
    assert page.evaluate("copies") == [BASE + "/community/6"]


def cancel_or_deny(page, handlers):
    share = setup(page, handlers)
    alert = page.locator(".share [role=alert]")
    for reason in ("AbortError", "NotAllowedError"):
        share.click()
        expect(share).to_be_disabled()
        page.evaluate("name => finishShare(name)", reason)
        expect(share).to_be_enabled()
        if reason == "AbortError":
            expect(alert).to_have_count(0)
        else:
            expect(alert).to_contain_text("웹 링크 복사")
    assert page.evaluate("calls.length === 2 && copies.length === 0")
    page.evaluate("""() => Object.defineProperty(navigator, "clipboard", { configurable: true,
      value: { writeText: async () => { throw new Error("blocked") } }
    })""")
    button(page, COPY).click()
    expect(field(page, "게시글 웹 링크")).to_have_value(BASE + "/community/6")


def closed_before_error(page, handlers):
    share = setup(page, handlers)
    share.press("Enter")
    expect(share).to_be_disabled()
    for _ in range(2):
        button(page, "공유").press("Enter")
    expect(share).to_be_disabled()
    page.evaluate("finishShare('NotAllowedError')")
    expect(share).to_be_enabled()
    expect(page.locator(".share [role=alert]")).to_have_count(0)
    assert page.evaluate("calls.length === 1 && copies.length === 0")
    page.evaluate("() => Object.defineProperty(navigator, 'canShare', { value: () => false })")
    share.click()
    expect(page.locator(".share [role=alert]")).to_contain_text("웹 링크 복사")
    assert page.evaluate("calls.length === 1 && copies.length === 0")


run(
    supported("/community/6", "/community/posts/6"),
    supported("/lost/3", "/lost/items/3"),
    supported("/errands/2", "/api/errands/2"),
    unavailable, cancel_or_deny, closed_before_error,
)
