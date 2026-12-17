"""Run after npm run build:vercel. No email or identity service is contacted."""
import secrets

from playwright.sync_api import expect

from isolated_web import BASE, PROFILE, button, field, login, run

SEND = "/auth/user/email-verification/send"
VERIFY = "/auth/user/email-verification/confirm"
SIGNUP = "/auth/user/signup"


PUBLIC = "/api/info/public"


def guide(version):
    return {"terms": {"status": "CONFIGURED", "url": "https://example.invalid/terms"},
            "termsVersion": version}


def signup(page, handlers):
    held, submitted = [], []
    address = "signup-fixture@dgsw.hs.kr"
    proof = {"verificationToken": secrets.token_hex(16), "expiresIn": 180}
    handlers["GET", PUBLIC] = lambda r: r.fulfill(json=guide("v1"))
    handlers["POST", SEND] = lambda r: r.fulfill(status=204)
    handlers["POST", VERIFY] = held.append
    def submit(route):
        assert route.request.post_data_json == {
            "email": address, "emailVerificationToken": proof["verificationToken"],
            "name": "합성 이름", "nickname": "합성 별명", "password": "Aa1!xx" + "가" * 22,
            "termsVersion": "v1",
        }
        submitted.append(route.request.method)
        route.fulfill(status=204)

    handlers["POST", SIGNUP] = submit
    page.goto(BASE + "/signup")
    field(page, "학교 이메일").fill(address)
    button(page, "인증번호 보내기").click()
    expect(field(page, "인증번호")).to_be_focused()
    page.keyboard.type("123456")
    with page.expect_request(BASE + VERIFY):
        button(page, "인증하기").click()
    button(page, "이메일 다시 입력").click()
    held.pop().fulfill(json=proof)
    expect(field(page, "학교 이메일")).to_have_value(address)
    expect(field(page, "학교 이메일")).to_be_focused()
    handlers["POST", VERIFY] = lambda r: r.fulfill(json=proof)
    button(page, "인증번호 보내기").click()
    expect(field(page, "인증번호")).to_have_value("")
    field(page, "인증번호").fill("123456")
    button(page, "인증하기").click()
    expect(field(page, "이름")).to_be_focused()
    field(page, "이름").fill("합성 이름")
    field(page, "닉네임").fill("합성 별명")
    page.get_by_role("checkbox").check()
    for size in [23, 22]:
        password = "Aa1!xx" + "가" * size
        field(page, "비밀번호").fill(password)
        field(page, "비밀번호 확인").fill(password)
        if size == 23:
            button(page, "가입하기").click()
            expect(page.get_by_role("alert")).to_contain_text("72바이트")
            assert not submitted
        else:
            with page.expect_request(BASE + SIGNUP):
                button(page, "가입하기").click()
    expect(page).to_have_url(BASE + "/login")
    assert submitted == ["POST"]
    expect(field(page, "학교 이메일")).to_have_value("")
    expect(field(page, "비밀번호")).to_have_value("")


def signup_terms_recovery(page, handlers):
    address = "terms-fixture@dgsw.hs.kr"
    requests = []
    versions = []

    def record(route):
        requests.append(route.request.post_data_json)
        route.fulfill(json={"verificationToken": "proof", "expiresIn": 900})

    def submit(route):
        versions.append(route.request.post_data_json.get("termsVersion"))
        if versions[-1] != "v2":
            if versions[-1] == "v1":
                handlers["GET", PUBLIC] = lambda r: r.fulfill(json=guide("v2"))
            route.fulfill(status=400, json={"code": "VALIDATION_FAILED", "message": "요청 값이 올바르지 않습니다."})
        else:
            route.fulfill(status=201, json={})

    handlers["POST", SEND] = handlers["POST", VERIFY] = record
    handlers["POST", SIGNUP] = submit
    handlers["GET", PUBLIC] = lambda r: r.fulfill(status=503, json={})
    page.goto(BASE + "/login")
    page.get_by_role("link", name="회원가입", exact=True).click()
    field(page, "학교 이메일").fill(address)
    button(page, "인증번호 보내기").click()
    field(page, "인증번호").fill("012345")
    button(page, "인증하기").click()
    field(page, "이름").fill("합성 학생")
    field(page, "닉네임").fill("별명")
    for label in ("비밀번호", "비밀번호 확인"):
        field(page, label).fill("Example1!")
    expect(page.get_by_role("alert")).to_contain_text("불러오지 못했어요")
    button(page, "가입하기").click()
    expect(page.get_by_text("가입 약관을 먼저 확인해주세요.")).to_be_visible()
    handlers["GET", PUBLIC] = lambda r: r.fulfill(json=guide(None))
    button(page, "약관 다시 불러오기").click()
    expect(page.get_by_text("가입 약관을 불러오지 못했어요.")).to_have_count(0)
    with page.expect_response(BASE + PUBLIC):
        button(page, "가입하기").click()
    expect(page.get_by_role("alert")).to_contain_text("관리자에게 문의")
    handlers["GET", PUBLIC] = lambda r: r.fulfill(json=guide("v1"))
    button(page, "약관 다시 불러오기").click()
    consent = page.get_by_role("checkbox")
    expect(consent).not_to_be_checked()
    button(page, "가입하기").click()
    assert versions == [None]
    consent.check()
    button(page, "가입하기").click()
    expect(page.get_by_role("link", name="이용약관 보기 (v2, 새 탭)")).to_have_attribute("href", "https://example.invalid/terms")
    expect(consent).not_to_be_checked()
    expect(field(page, "닉네임")).to_have_value("별명")
    consent.check()
    button(page, "가입하기").click()
    expect(page).to_have_url(BASE + "/login")
    assert versions == [None, "v1", "v2"]
    assert requests == [{"email": address}, {"email": address, "code": "012345"}]


def signup_verification_recovery(page, handlers):
    address = "verification-fixture@dgsw.hs.kr"
    handlers["POST", SEND] = lambda r: r.fulfill(status=204)
    handlers["POST", VERIFY] = lambda r: r.fulfill(json={
        "verificationToken": secrets.token_hex(16), "expiresIn": 180,
    })
    submissions = []
    # A request event can precede the intercepted route. Reply from the
    # handler and check both proofs only after the resulting navigation.
    def submit(route):
        assert "termsVersion" not in route.request.post_data_json
        submissions.append(route.request.post_data_json["emailVerificationToken"])
        if len(submissions) == 1:
            route.fulfill(status=400, json={
                "code": "EMAIL_VERIFICATION_REQUIRED", "message": "이메일 인증을 완료해주세요.",
            })
        else:
            route.fulfill(status=204)

    handlers["POST", SIGNUP] = submit
    page.goto(BASE + "/login")
    page.get_by_role("link", name="회원가입", exact=True).click()
    field(page, "학교 이메일").fill(address)
    for attempt in range(2):
        button(page, "인증번호 보내기").click()
        field(page, "인증번호").fill("123456")
        button(page, "인증하기").click()
        field(page, "이름").fill("검수용")
        field(page, "닉네임").fill("합성")
        for label in ("비밀번호", "비밀번호 확인"):
            field(page, label).fill("Demo-fixture1!")
        with page.expect_request(BASE + SIGNUP):
            button(page, "가입하기").click()
        if attempt == 0:
            expect(field(page, "학교 이메일")).to_have_value(address)
            expect(page.get_by_role("alert")).to_contain_text("다시 인증")
            expect(field(page, "비밀번호")).to_have_count(0)
    expect(page).to_have_url(BASE + "/login")
    assert len(submissions) == 2 and submissions[0] != submissions[1]


def guides_during_auth(page, handlers):
    for entry, action, endpoint, code in [
        ("회원가입", "인증번호 보내기", SEND, "인증번호"),
        ("비밀번호 찾기", "재설정 코드 요청", "/auth/user/password-reset/otp/send", "재설정 코드"),
    ]:
        sends = []
        def send(route):
            sends.append(1)
            route.fulfill(status=204)

        handlers["POST", endpoint] = send
        page.goto(BASE + "/login")
        page.get_by_role("link", name=entry, exact=True).click()
        field(page, "학교 이메일").fill("guides-fixture@dgsw.hs.kr")
        button(page, action).click()
        field(page, code).fill("123456")
        legal = page.get_by_role("link", name="이용약관 · 개인정보처리방침 (새 탭)")
        with page.expect_popup() as popup:
            legal.press("Enter")
        expect(popup.value.get_by_role("heading", name="이용 안내")).to_be_visible()
        expect(popup.value.get_by_text("개인정보처리방침", exact=True)).to_be_visible()
        popup.value.close()
        expect(field(page, code)).to_have_value("123456")
        assert len(sends) == 1


def auth_navigation_focus(page, handlers):
    page.set_viewport_size({**page.viewport_size, "height": 220})
    page.goto(BASE + "/login")
    for label in ["회원가입", "로그인으로 돌아가기", "비밀번호 찾기", "로그인으로 돌아가기"]:
        link = page.get_by_role("link", name=label, exact=True)
        link.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("main")).to_be_focused()
        expect(page.get_by_role("heading", level=1)).to_be_in_viewport()
        page.keyboard.press("Tab")
        expect(field(page, "학교 이메일")).to_be_focused()


def profile_recovery(page, handlers):
    handlers["GET", PROFILE] = lambda r: r.fulfill(status=503, json={})
    handlers["POST", "/auth/user/logout/current"] = lambda r: r.fulfill(status=204)
    login(page, "/login")
    expect(button(page, "다시 시도")).to_be_visible()
    with page.expect_request(BASE + "/auth/user/logout/current"):
        button(page, "로그아웃").click()
    expect(button(page, "로그인")).to_be_enabled()
    expect(page).to_have_url(BASE + "/login")
    assert page.evaluate("sessionStorage.length") == 0


run(signup, signup_terms_recovery, signup_verification_recovery, guides_during_auth, auth_navigation_focus, profile_recovery)
