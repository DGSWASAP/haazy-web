import React, { useState, useEffect, useRef } from "react";
import { Auth, Guides } from "../data";
import { REGEX } from "../constants/regex";
import { validateNewPassword } from "../constants/password";
import { Form, Field, Action, Link, go, useData, useRequestScope } from "./common";
import { lazyRoute, RouteContent } from "./routeContent";

const PasswordReset = lazyRoute(() => import("./passwordReset"));

const googleLoadError = "Google 인증 화면을 열 수 없습니다.";
const googleButtonUrl = "https://accounts.google.com/gsi/button";
const googleButtonSelector = `iframe[src="${googleButtonUrl}"],iframe[src^="${googleButtonUrl}?"]`;
let googleSdk, initializedClientId;
let nextButtonId = 0;
const googleCredentials = new Map();

function getGoogleIdentity() {
  const identity = window.google?.accounts?.id;
  return typeof identity?.initialize === "function" &&
    typeof identity.renderButton === "function" ? identity : null;
}

function loadGoogleSdk() {
  const identity = getGoogleIdentity();
  if (identity) return Promise.resolve(identity);
  googleSdk ??= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    const fail = (message) => {
      clearTimeout(timer);
      script.remove();
      reject(Error(message));
    };
    const timer = setTimeout(() => fail("Google 연결 시간이 초과되었습니다."), 15000);
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = () => {
      const loaded = getGoogleIdentity();
      if (!loaded) return fail(googleLoadError);
      clearTimeout(timer);
      resolve(loaded);
    };
    script.onerror = () => fail(googleLoadError);
    document.head.append(script);
  }).catch((error) => {
    googleSdk = undefined;
    throw error;
  });
  return googleSdk;
}

function hasVisibleButtonBox(frame, container) {
  const box = frame.getBoundingClientRect();
  const slot = container.getBoundingClientRect();
  if (Math.min(box.right, slot.right) - Math.max(box.left, slot.left) < 32 ||
      Math.min(box.bottom, slot.bottom) - Math.max(box.top, slot.top) < 24) return false;
  for (let el = frame; el !== container; el = el.parentElement) {
    const style = getComputedStyle(el);
    if (style.visibility !== "visible" || Number(style.opacity) === 0) return false;
  }
  return true;
}

export function Google({ onCredential, emailAlternative = false }) {
  const node = useRef(null),
    cb = useRef(onCredential),
    [phase, setPhase] = useState("loading"),
    [pending, setPending] = useState(false),
    [message, setMessage] = useState(""),
    [attempt, setAttempt] = useState(0);
  cb.current = onCredential;
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const container = node.current;
    const state = `haazy-google-${++nextButtonId}`;
    let observer, frameObserver, deadline, renderedWidth, submitting = false;
    const loaded = new WeakSet();
    function stopWatching() {
      clearTimeout(deadline);
      observer?.disconnect();
      frameObserver?.disconnect();
    }
    const fail = (error) => {
      if (signal.aborted) return;
      controller.abort();
      stopWatching();
      googleCredentials.delete(state);
      container.replaceChildren();
      setMessage(error.message || googleLoadError);
      setPhase("error");
    };

    // A cross-origin frame's load event also fires for some error pages.
    // Check the visible box and keep manual recovery available even after load.
    function checkFrame() {
      if (signal.aborted) return;
      const frame = container.querySelector(googleButtonSelector);
      const ready = frame && loaded.has(frame) && hasVisibleButtonBox(frame, container);
      setPhase(ready ? "ready" : "loading");
      if (ready) {
        clearTimeout(deadline);
        deadline = undefined;
      } else {
        deadline ??= setTimeout(() => fail(Error("Google 버튼을 표시할 수 없습니다.")), 15000);
      }
    }
    container.addEventListener("load", ({ target }) => {
      if (target instanceof HTMLIFrameElement && target.matches(googleButtonSelector)) {
        loaded.add(target);
        observer?.observe(target);
        checkFrame();
      }
    }, { capture: true, signal });

    container.addEventListener("transitionend", checkFrame, { signal });
    container.addEventListener("animationend", checkFrame, { signal });

    (async () => {
      const config = await Auth.getGoogleConfig(signal);
      if (signal.aborted) return;
      const clientId = typeof config?.clientId === "string" && config.clientId.trim();
      if (!clientId) throw Error("Google 연결이 설정되지 않았습니다.");
      const identity = await loadGoogleSdk();
      if (signal.aborted || !container.isConnected) return;

      // GIS shares one callback per page. Its button state identifies the
      // mounted button that started the flow, even after a route change.
      if (initializedClientId !== clientId) {
        identity.initialize({
          client_id: clientId,
          auto_select: false,
          callback: ({ state, credential }) => googleCredentials.get(state)?.(credential),
        });
        initializedClientId = clientId;
      }
      googleCredentials.set(state, async (credential) => {
        if (signal.aborted || !container.isConnected || submitting) return;
        submitting = true;
        setPending(true);
        setMessage("");
        try {
          await cb.current(credential, signal);
        } catch (error) {
          if (!signal.aborted) setMessage(error.message || "Google 인증을 다시 진행해주세요.");
        } finally {
          submitting = false;
          setPending(false);
        }
      });

      const render = () => {
        const width = Math.min(container.clientWidth, 400);
        if (signal.aborted || !width || width === renderedWidth) return;
        try {
          container.replaceChildren();
          identity.renderButton(container, {
            theme: "outline",
            size: "large",
            shape: "pill",
            text: "continue_with",
            logo_alignment: "center",
            locale: "ko",
            width: String(width),
            state,
          });
          renderedWidth = width;
          checkFrame();
        } catch (error) {
          fail(error);
        }
      };
      frameObserver = new MutationObserver(checkFrame);
      frameObserver.observe(container, {
        childList: true, subtree: true, attributes: true,
        attributeFilter: ["style", "class", "hidden", "width", "height"],
      });
      observer = new ResizeObserver(() => {
        render();
        checkFrame();
      });
      observer.observe(container);
      render();
    })().catch(fail);

    return () => {
      controller.abort();
      stopWatching();
      googleCredentials.delete(state);
      container.replaceChildren();
    };
  }, [attempt]);

  function retry() {
    setPhase("loading");
    setMessage("");
    setAttempt((value) => value + 1);
  }

  return (
    <div className="google-signin" aria-busy={pending}>
      <div className="google-signin-slot" hidden={phase === "error"}>
        <div className="google-signin-mount" inert={phase !== "ready" || pending} ref={node} />
        {phase === "loading" && <p role="status">Google 로그인 준비 중…</p>}
      </div>
      {message && <p className="error" role="alert">{message}</p>}
      {phase === "error" && (
        <>
          {emailAlternative && <p>위의 이메일과 비밀번호로 로그인할 수 있습니다.</p>}
          <button type="button" disabled={pending} onClick={retry}>다시 시도</button>
        </>
      )}
      {phase === "ready" && (
        <details className="google-signin-help">
          <summary>Google 버튼이 보이지 않거나 작동하지 않나요?</summary>
          {emailAlternative && <p>위의 이메일과 비밀번호로 로그인할 수 있습니다.</p>}
          <button type="button" disabled={pending} onClick={retry}>다시 시도</button>
        </details>
      )}
    </div>
  );
}
// Keep the countdown local to this step. The server decides whether a code
// is still valid, including after the browser has been suspended.
function SignupCode({ email, request, retryAt, onCooldown, onVerified }) {
  const [clock, setClock] = useState(Date.now);
  const [resending, setResending] = useState(false);
  const [revision, setRevision] = useState(0);
  const seconds = Math.max(0, Math.ceil((retryAt - clock) / 1000));
  useEffect(() => {
    function tick() {
      const now = Date.now();
      setClock(now);
      if (now >= retryAt) clearInterval(timer);
    }
    const timer = setInterval(tick, 1000);
    tick();
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [retryAt]);

  async function resend() {
    if (Date.now() < retryAt) return;
    const signal = request.start();
    setResending(true);
    try {
      await Auth.sendEmailVerification(email, signal);
      if (signal.aborted) return;
      onCooldown();
      setRevision((value) => value + 1);
    } catch (error) {
      if (signal.aborted) return;
      if (error.status === 429) onCooldown();
      throw error;
    } finally {
      if (!signal.aborted) setResending(false);
    }
  }

  return (
    <Form
      key={revision}
      label="인증하기"
      disabled={resending}
      onSave={async ({ code }) => {
        const signal = request.start();
        const receipt = await Auth.confirmEmailVerification(email, code, signal);
        if (signal.aborted) return;
        if (!receipt?.verificationToken || !(receipt.expiresIn > 0))
          throw Error("인증 응답을 확인해주세요.");
        onVerified(receipt);
      }}
    >
      <Field
        name="code"
        label="인증번호"
        pattern="[0-9]{6}"
        inputMode="numeric"
        autoFocus
        aria-describedby="signup-code-email signup-code-help"
        autoComplete="one-time-code"
      />
      <small id="signup-code-help">가장 최근에 받은 인증번호를 입력해 주세요. 발급 후 1분간 유효해요.</small>
      <Action fn={resend} disabled={seconds > 0} pendingText="인증번호를 보내고 있어요."
        aria-label="인증번호 다시 보내기" aria-describedby="signup-resend-timer">
        인증번호 다시 보내기
        <span id="signup-resend-timer" role="timer">{seconds ? `(${seconds}초)` : ""}</span>
      </Action>
    </Form>
  );
}

export function AuthPage({ route, logoutWarning, storageWarning }) {
  const reset = route.split("?")[0] === "/login/reset-password";
  const signup = route.startsWith("/signup"),
    [step, setStep] = useState(0),
    [email, setEmail] = useState(""),
    [retryAt, setRetryAt] = useState(0),
    [expired, setExpired] = useState(false),
    [proof, setProof] = useState(null);
  const emailRequest = useRequestScope();
  const terms = useData(Guides.getSignupTerms, [proof], { enabled: signup && step === 2 });
  const recentCodes = useRef(new Map());

  function startCooldown(address) {
    const now = Date.now();
    for (const [key, until] of recentCodes.current) {
      if (until <= now) recentCodes.current.delete(key);
    }
    const until = now + 60_000;
    recentCodes.current.set(address, until);
    setRetryAt(until);
  }

  const page = useRef(null);
  const loginLink = useRef(null);

  async function loginWithEmail(email, password) {
    if (await Auth.login(email, password, emailRequest.start())) next();
  }
  async function loginWithGoogle(credential, signal) {
    try {
      if (await Auth.googleLogin(credential, signal)) next();
    } catch (error) {
      if (error.status === 404 && error.data?.code === "GOOGLE_ACCOUNT_NOT_REGISTERED") {
        throw Error("이 Google 계정은 Haazy에 연결되어 있지 않아요. 기존 회원은 학교 이메일로 로그인한 뒤 설정 → Google 계정 연결을 선택해주세요. 처음이라면 아래에서 회원가입을 진행해주세요.");
      }
      throw error;
    }
  }
  function restartSignup(hasExpired) {
    emailRequest.cancel();
    setProof(null);
    setExpired(hasExpired);
    if (hasExpired) recentCodes.current.delete(email);
    setStep(0);
  }
  const next = () => {
    if (["/", "/login", "/signup"].includes(location.pathname)) go("/", true);
  };
  useEffect(() => {
    document.title = (reset ? "비밀번호 찾기" : signup ? "회원가입" : "로그인") + " · Haazy";
    window.scrollTo(0, 0);
    page.current?.focus({ preventScroll: true });
  }, [signup, reset]);
  return (
    <main className="auth" ref={page} tabIndex="-1" aria-labelledby="auth-heading">
      <div className="authbrand">
        <img src="/brand/wordmark-deco.svg" alt="Haazy" />
      </div>
      <div className="authart" aria-hidden="true">
        {/* Above 700px both decorations use 70% of the first 1fr / 0.9fr grid column. */}
        <img
          className="authheart"
          src="/brand/blue-heart.webp"
          srcSet="/brand/blue-heart-220.webp 220w, /brand/blue-heart-440.webp 440w, /brand/blue-heart.webp 550w"
          sizes="(max-width: 700px) 205px, 37vw"
          alt=""
        />
        <img
          className="authflower"
          src="/brand/green-flower.webp"
          srcSet="/brand/green-flower-220.webp 220w, /brand/green-flower-440.webp 440w, /brand/green-flower.webp 550w"
          sizes="(max-width: 700px) 208px, 37vw"
          alt=""
        />
        <img className="authmascot" src="/brand/logo-char.svg" alt="" />
      </div>
      <div className="authform">
        <img
          className="mobileword"
          src="/brand/wordmark-deco.svg"
          alt="Haazy"
        />
        <h1 id="auth-heading">
          {reset ? "비밀번호 찾기" : signup ? (
            "Create your account."
          ) : (
            <>
              Sign in to
              <br />
              your account.
            </>
          )}
        </h1>
        {(["connected", "vercel"].includes(import.meta.env.MODE)) && <p className="offlinenote">실제 학교 계정을 사용하세요.</p>}
        {!signup && !reset && storageWarning && (
          <p className="error" role="alert">
            브라우저에 남은 로그인 정보를 지우지 못했어요.
            {logoutWarning && " 서버 세션 종료도 확인하지 못했어요."}
            {" "}공용 기기라면 이 탭을 닫고 사이트 데이터를 지워 주세요.
          </p>
        )}
        {!signup && !reset && !storageWarning && logoutWarning && (
          <p className="error" role="alert">
            이 브라우저에서는 로그아웃했지만 서버 세션 종료를 확인하지 못했습니다.
          </p>
        )}
        {reset ? (
          <>
            <RouteContent><PasswordReset loginLink={loginLink} /></RouteContent>
            <p className="joinline"><Link ref={loginLink} to="/login">로그인으로 돌아가기</Link></p>
          </>
        ) : signup ? (
          <>
            {step === 0 ? (
              <Form
                key="send"
                label="인증번호 보내기"
                onSave={async (d) => {
                  const address = d.email.trim().replace(/@dgsw\.hs\.kr$/i, "@dgsw.hs.kr");
                  if (!REGEX.EMAIL.test(address))
                    throw Error("학교 이메일을 입력해주세요.");
                  const until = recentCodes.current.get(address);
                  if (until > Date.now()) {
                    setExpired(false);
                    setEmail(address);
                    setRetryAt(until);
                    setStep(1);
                    return;
                  }
                  const signal = emailRequest.start();
                  setExpired(false);
                  await Auth.sendEmailVerification(address, signal);
                  if (signal.aborted) return;
                  setEmail(address);
                  startCooldown(address);
                  setStep(1);
                }}
              >
                {expired && <p role="alert">이메일 인증이 더 이상 유효하지 않아요. 다시 인증해주세요.</p>}
                <Field
                  name="email"
                  label="학교 이메일"
                  type="email"
                  value={email}
                  autoFocus={Boolean(email)}
                  maxLength={254}
                  autoComplete="email"
                  aria-describedby={email && !expired ? "signup-code-reuse" : undefined}
                />
                {email && !expired && (
                  <small id="signup-code-reuse">1분 안에 같은 이메일로 다시 진행하면 기존 인증번호를 사용해요.</small>
                )}
              </Form>
            ) : step === 1 ? (
              <>
                <p id="signup-code-email">{email}</p>
                <SignupCode
                  email={email}
                  request={emailRequest}
                  retryAt={retryAt}
                  onCooldown={() => startCooldown(email)}
                  onVerified={({ verificationToken, expiresIn }) => {
                    setProof({ token: verificationToken, expires: Date.now() + expiresIn * 1000 });
                    setStep(2);
                  }}
                />
                <button onClick={() => restartSignup(false)}>이메일 다시 입력</button>
              </>
            ) : (
              <Form
                key="signup"
                label="가입하기"
                onSave={async (d) => {
                  if (Date.now() >= proof.expires) {
                    restartSignup(true);
                    return;
                  }
                  if (!d.name.trim()) throw Error("이름을 입력해주세요.");
                  if (!d.nickname.trim()) throw Error("닉네임을 입력해주세요.");
                  validateNewPassword(d.password);
                  if (d.password !== d.confirm) throw Error("비밀번호가 서로 다릅니다.");
                  if (!terms.data) throw Error("가입 약관을 먼저 확인해주세요.");
                  if (terms.data.version && !d.consent) throw Error("이용약관에 동의해주세요.");
                  const signal = emailRequest.start();
                  try {
                    await Auth.signup({
                      ...d,
                      email,
                      emailVerificationToken: proof.token,
                      termsVersion: terms.data.version,
                    }, signal);
                  } catch (error) {
                    if (signal.aborted) return;
                    if (error.data?.code === "VALIDATION_FAILED") {
                      if (/^(email|name|nickname|password|emailVerificationToken):/.test(error.data.message))
                        throw error;
                      terms.reload();
                      if (!terms.data.version)
                        throw Error("현재 가입 약관 버전을 확인할 수 없어요. 약관을 다시 불러온 뒤에도 문제가 계속되면 관리자에게 문의해주세요.");
                      throw Error("가입 정보를 확인하지 못했어요. 입력 내용과 최신 이용약관을 확인하고 다시 동의해주세요.");
                    }
                    if (error.data?.code !== "EMAIL_VERIFICATION_REQUIRED") throw error;
                    restartSignup(true);
                    return;
                  }
                  if (!signal.aborted) go("/login");
                }}
              >
                <Field name="name" label="이름" maxLength={30} autoFocus />
                <Field name="nickname" label="닉네임" maxLength={30} />
                <Field
                  name="password"
                  label="비밀번호"
                  type="password"
                  autoComplete="new-password"
                  minLength={8}
                  aria-describedby="signup-password-rule"
                />
                <small id="signup-password-rule">영문·숫자·특수문자 포함 8~72자, UTF-8 최대 72바이트</small>
                <Field
                  name="confirm"
                  label="비밀번호 확인"
                  type="password"
                  autoComplete="new-password"
                />
                {terms.busy ? <small role="status">가입 약관을 확인하고 있어요…</small> : terms.error ? (
                  <div>
                    <p role="alert">가입 약관을 불러오지 못했어요.</p>
                    <button type="button" onClick={terms.reload}>약관 다시 불러오기</button>
                  </div>
                ) : terms.data.version ? (
                  <>
                    <a href={terms.data.url} target="_blank" rel="noreferrer">
                      이용약관 보기 ({terms.data.version}, 새 탭)
                    </a>
                    <label className="check" key={terms.data.version}>
                      <input name="consent" type="checkbox" required />
                      이용약관에 동의합니다 (필수)
                    </label>
                  </>
                ) : (
                  <button type="button" onClick={terms.reload}>약관 다시 불러오기</button>
                )}
              </Form>
            )}
            <Link to="/login">로그인으로 돌아가기</Link>
          </>
        ) : (
          <>
            <Form
              label="로그인"
              onSave={(d) => loginWithEmail(d.email, d.password)}
            >
              <Field
                name="email"
                label="학교 이메일"
                type="email"
                autoComplete="username"
                placeholder="name@dgsw.hs.kr"
              />
              <Field
                name="password"
                label="비밀번호"
                type="password"
                autoComplete="current-password"
                placeholder="••••••••"
              />
            </Form>
            {import.meta.env.MODE !== "vercel" && document.querySelector('meta[name="haazy-fixture"]') && (
              <small className="offlinenote">
                읽기 전용 미리보기 · demo@dgsw.hs.kr / demo-only
              </small>
            )}
            <Google emailAlternative key={route} onCredential={loginWithGoogle} />
            <p className="joinline">
              <Link to="/login/reset-password">비밀번호 찾기</Link> · 계정이 없나요? <Link to="/signup">회원가입</Link>
            </p>
            {import.meta.env.MODE === "demo" && (
              <details className="demologin">
                <summary>로컬 검수용 합성 계정</summary>
                {["학생", "관리자"].map((n, i) => (
                  <Action
                    key={n}
                    fn={async () => {
                      await loginWithEmail(
                        i ? "admin@dgsw.hs.kr" : "demo@dgsw.hs.kr",
                        "demo-only",
                      );
                    }}
                  >
                    {n} 계정으로 둘러보기
                  </Action>
                ))}
              </details>
            )}
          </>
        )}
        <Link className="authlegal" to="/guides"
          target={signup || reset ? "_blank" : undefined}
          rel={signup || reset ? "noopener" : undefined}>
          <span>이용약관</span> · <span>개인정보처리방침{(signup || reset) && " (새 탭)"}</span>
        </Link>
      </div>
    </main>
  );
}
