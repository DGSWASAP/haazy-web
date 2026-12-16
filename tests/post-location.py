"""Browser position prompts in the real editor. No device permission or external lookup."""
from playwright.sync_api import expect

from isolated_web import BASE, button, field, login, run

MOCK = """
window.requests = [];
Object.defineProperty(navigator, "geolocation", {
  configurable: true,
  value: { getCurrentPosition(ok, fail, options) { window.requests.push({ok, fail, options}); } },
});
"""


def enter(page, title="심부름 요청", mock=MOCK):
    page.add_init_script(mock)
    login(page, "/write")
    page.get_by_role("link", name=title, exact=True).press("Enter")
    place = field(page, "장소")
    expect(place).to_be_editable()
    use = button(page, "현재 위치 사용")
    expect(use).to_have_accessible_description("장소를 직접 입력하거나 현재 위치를 사용하세요. 현재 위치는 위도와 경도로 게시돼요.")
    return place, use


def position(page, index=0):
    page.evaluate("(i) => requests[i].ok({coords:{latitude:12.34567,longitude:-10.00123}})", index)


def manual_and_success(page, handlers):
    place, use = enter(page)
    expect(place).not_to_have_attribute("required")
    assert page.evaluate("requests.length") == 0
    use.press("Enter")
    expect(use).to_be_disabled()
    expect(page.get_by_text("위치를 확인하고 있어요…")).to_be_visible()
    assert page.evaluate("requests[0].options.timeout") == 10000
    place.fill("동아리실")
    expect(use).to_be_enabled()
    use.click()
    position(page)
    expect(place).to_have_value("동아리실")
    expect(use).to_be_disabled()
    position(page, 1)
    expect(place).to_have_value("위도 12.346, 경도 -10.001")
    expect(page.get_by_text("좌표를 입력했어요.", exact=False)).to_be_visible()
    place.fill("한빛관 1층")
    expect(page.get_by_text("좌표를 입력했어요.", exact=False)).to_have_count(0)
    assert page.evaluate("requests.length") == 2


def timeout_and_late_answer(page, handlers):
    page.clock.install()
    place, use = enter(page, "분실·습득물 등록")
    expect(place).to_have_attribute("required", "")
    place.fill("도서관 앞")
    use.click()
    page.clock.fast_forward(30001)
    expect(use).to_be_enabled()
    expect(page.get_by_role("alert")).to_contain_text("시간이 지났어요")
    position(page)
    expect(place).to_have_value("도서관 앞")
    page.get_by_role("combobox", name="유형").select_option("FOUND")
    use.click()
    position(page, 1)
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(place).to_have_value("위도 12.346, 경도 -10.001")


def denial_and_invalid_position(page, handlers):
    place, use = enter(page, "분실·습득물 등록")
    place.fill("체육관")
    for index, text in enumerate(["위치 권한", "위치를 확인할 수 없어요", "시간이 지났어요"]):
        use.click()
        page.evaluate("(i) => requests[i].fail({code:i+1})", index)
        expect(page.get_by_role("alert")).to_contain_text(text)
        expect(place).to_have_value("체육관")
        expect(use).to_be_enabled()
    use.click()
    page.evaluate("requests[3].ok({coords:{latitude:91,longitude:NaN}})")
    expect(page.get_by_role("alert")).to_contain_text("위치를 확인할 수 없어요")
    place.fill("매점 옆")
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(place).to_have_value("매점 옆")


def unsupported(page, handlers):
    place, use = enter(page, mock="Object.defineProperty(navigator,'geolocation',{value:undefined});")
    use.press("Enter")
    expect(page.get_by_role("alert")).to_contain_text("직접 입력")
    place.fill("본관 2층")
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(place).to_have_value("본관 2층")


def submit_while_prompting(page, handlers):
    pending = []
    path = "/api/errands"
    handlers["POST", path] = pending.append
    place, use = enter(page)
    field(page, "제목").fill("책 반납")
    page.get_by_role("textbox", name="내용", exact=True).fill("대출한 책을 반납해 주세요.")
    field(page, "보상 포인트").fill("300")
    place.fill("도서관")
    use.click()
    with page.expect_request(BASE + path):
        button(page, "게시글 등록").press("Enter")
    assert len(pending) == 1
    assert "도서관" in pending[0].request.post_data_json["content"]
    position(page)
    expect(place).to_have_value("도서관")
    pending[0].fulfill(status=400, json={})
    expect(place).to_be_editable()
    expect(place).to_have_value("도서관")


def leave_while_prompting(page, handlers):
    _, use = enter(page)
    use.click()
    page.go_back()
    page.get_by_role("link", name="분실·습득물 등록").click()
    place = field(page, "장소")
    place.fill("본관 앞")
    position(page)
    expect(place).to_have_value("본관 앞")
    expect(button(page, "현재 위치 사용")).to_be_enabled()


run(manual_and_success, timeout_and_late_answer, denial_and_invalid_position,
    unsupported, submit_while_prompting, leave_while_prompting)
