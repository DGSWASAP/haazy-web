"""Guard the connected-mode listener before any automated test supplies credentials."""
from urllib.request import ProxyHandler, build_opener

def require_test_listener(base):
    if base == "http://127.0.0.1:3000":
        with build_opener(ProxyHandler({})).open(base+"/login",timeout=4) as response:
            if response.headers.get("X-Haazy-Isolated-Test") != "synthetic-spring":
                raise RuntimeError("합성 Spring용 테스트 리스너가 필요합니다.")
