import React, { useState, useEffect, useRef } from "react";
import { Auth } from "../data";
import { REGEX } from "../constants/regex";
import { Form, Field, Action, Link, go } from "./common";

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
        setMessage("");
        try {
          await cb.current(credential, signal);
        } catch (error) {
          if (!signal.aborted) setMessage(error.message || "Google 인증을 다시 진행해주세요.");
        } finally {
          submitting = false;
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
    <div className="google-signin">
      <div className="google-signin-slot" hidden={phase === "error"}>
        <div className="google-signin-mount" inert={phase !== "ready"} ref={node} />
        {phase === "loading" && <p role="status">Google 로그인 준비 중…</p>}
      </div>
      {message && <p className="error" role="alert">{message}</p>}
      {phase === "error" && (
        <>
          {emailAlternative && <p>위의 이메일과 비밀번호로 로그인할 수 있습니다.</p>}
          <button type="button" onClick={retry}>다시 시도</button>
        </>
      )}
      {phase === "ready" && (
        <details className="google-signin-help">
          <summary>Google 버튼이 보이지 않거나 작동하지 않나요?</summary>
          {emailAlternative && <p>위의 이메일과 비밀번호로 로그인할 수 있습니다.</p>}
          <button type="button" onClick={retry}>다시 시도</button>
        </details>
      )}
    </div>
  );
}
export function AuthPage({ route, logoutWarning }) {
  const signup = route.startsWith("/signup"),
    [step, setStep] = useState(0),
    [email, setEmail] = useState(""),
    [proof, setProof] = useState(null);
  const next = () => {
    if (["/", "/login", "/signup"].includes(location.pathname)) go("/", true);
  };
  useEffect(() => {
    document.title = (signup ? "회원가입" : "로그인") + " · Haazy";
    setStep(0);
    setProof(null);
  }, [signup]);
  return (
    <main className="auth">
      <div className="authbrand">
        <img src="/brand/wordmark-deco.svg" alt="Haazy" />
      </div>
      <div className="authart" aria-hidden="true">
        <img
          className="authheart"
          src="/brand/blue-heart.webp"
          srcSet="/brand/blue-heart-220.webp 220w, /brand/blue-heart-440.webp 440w, /brand/blue-heart.webp 550w"
          sizes="(max-width: 700px) 205px, 550px"
          alt=""
        />
        <img
          className="authflower"
          src="/brand/green-flower.webp"
          srcSet="/brand/green-flower-220.webp 220w, /brand/green-flower-440.webp 440w, /brand/green-flower.webp 550w"
          sizes="(max-width: 700px) 208px, 550px"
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
        <h1>
          {signup ? (
            "Create your account."
          ) : (
            <>
              Sign in to
              <br />
              your account.
            </>
          )}
        </h1>
        {(["connected", "vercel"].includes(import.meta.env.MODE)) && <p className="offlinenote">Haazy 서버 연동 · 실제 학교 계정을 사용하세요.</p>}
        {!signup && logoutWarning && (
          <p className="error" role="alert">
            이 브라우저에서는 로그아웃했지만 서버 세션 종료를 확인하지 못했습니다.
          </p>
        )}
        {signup ? (
          <>
            {step === 0 ? (
              <Form
                label="인증번호 보내기"
                onSave={async (d) => {
                  if (!REGEX.EMAIL.test(d.email))
                    throw Error("학교 이메일을 입력해주세요.");
                  await Auth.sendEmailVerification(d.email);
                  setEmail(d.email);
                  setStep(1);
                }}
              >
                <Field
                  name="email"
                  label="학교 이메일"
                  type="email"
                  autoComplete="email"
                />
              </Form>
            ) : step === 1 ? (
              <>
                <p>{email}</p>
                <Form
                  label="인증하기"
                  onSave={async (d) => {
                    const v = await Auth.confirmEmailVerification(
                      email,
                      d.code,
                    );
                    if (!v?.verificationToken || !(v.expiresIn > 0))
                      throw Error("인증 응답을 확인해주세요.");
                    setProof({
                      token: v.verificationToken,
                      expires: Date.now() + v.expiresIn * 1000,
                    });
                    setStep(2);
                  }}
                >
                  <Field
                    name="code"
                    label="인증번호"
                    pattern="[0-9]{6}"
                    autoComplete="one-time-code"
                  />
                </Form>
                <button onClick={() => setStep(0)}>이메일 다시 입력</button>
              </>
            ) : (
              <Form
                label="가입하기"
                onSave={async (d) => {
                  if (Date.now() >= proof.expires) {
                    setStep(0);
                    throw Error("다시 인증해주세요.");
                  }
                  if (
                    d.password !== d.confirm ||
                    !REGEX.PASSWORD.test(d.password)
                  )
                    throw Error(
                      "영문·숫자·특수문자를 포함한 비밀번호를 확인해주세요.",
                    );
                  await Auth.signup({
                    ...d,
                    email,
                    emailVerificationToken: proof.token,
                  });
                  go("/login");
                }}
              >
                <Field name="name" label="이름" maxLength={30} />
                <Field name="nickname" label="닉네임" maxLength={30} />
                <Field
                  name="password"
                  label="비밀번호"
                  type="password"
                  autoComplete="new-password"
                  minLength={8}
                />
                <Field
                  name="confirm"
                  label="비밀번호 확인"
                  type="password"
                  autoComplete="new-password"
                />
              </Form>
            )}
            <Link to="/login">로그인으로 돌아가기</Link>
          </>
        ) : (
          <>
            <Form
              label="로그인"
              onSave={async (d) => {
                await Auth.login(d.email, d.password);
                next();
              }}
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
            <Google
              emailAlternative
              key={route}
              onCredential={async (t, s) => {
                await Auth.googleLogin(t, s);
                if (!s.aborted) next();
              }}
            />
            <p className="joinline">
              계정이 없나요? <Link to="/signup">회원가입</Link>
            </p>
            {import.meta.env.MODE === "demo" && (
              <details className="demologin">
                <summary>로컬 검수용 합성 계정</summary>
                {["학생", "관리자"].map((n, i) => (
                  <Action
                    key={n}
                    fn={async () => {
                      await Auth.login(
                        i ? "admin@dgsw.hs.kr" : "demo@dgsw.hs.kr",
                        "demo-only",
                      );
                      next();
                    }}
                  >
                    {n} 계정으로 둘러보기
                  </Action>
                ))}
              </details>
            )}
          </>
        )}
        <Link className="authlegal" to="/guides">
          이용약관 · 개인정보처리방침
        </Link>
      </div>
    </main>
  );
}
