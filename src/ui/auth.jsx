import React, { useState, useEffect, useRef } from "react";
import { Auth } from "../data";
import { REGEX } from "../constants/regex";
import { Form, Field, Action, Link, go, Feedback, useTask } from "./common";
export function Google({ onCredential }) {
  const node = useRef(),
    cb = useRef(onCredential),
    [status, set] = useState(""),
    [enabled, start] = useState(false);
  cb.current = onCredential;
  useEffect(() => {
    if (!enabled) return;
    const c = new AbortController();
    let script, timer;
    (async () => {
      const cfg = await Auth.getGoogleConfig(c.signal);
      if (!cfg?.clientId) throw Error("Google 연결이 설정되지 않았습니다.");
      if (!window.google?.accounts?.id)
        await new Promise((resolve, reject) => {
          script = document.createElement("script");
          script.src = "https://accounts.google.com/gsi/client";
          script.async = true;
          script.onload = resolve;
          script.onerror = () =>
            reject(Error("Google 인증 화면을 열 수 없습니다."));
          timer = setTimeout(
            () => reject(Error("Google 연결 시간이 초과되었습니다.")),
            15000,
          );
          document.head.append(script);
        });
      if (c.signal.aborted) return;
      const g = window.google.accounts.id;
      g.initialize({
        client_id: cfg.clientId,
        auto_select: false,
        callback: (r) => {
          if (!c.signal.aborted)
            Promise.resolve(cb.current(r.credential, c.signal)).catch((e) => {
              if (!c.signal.aborted) set(e.message);
            });
        },
      });
      g.renderButton(node.current, {
        theme: "outline",
        size: "large",
        locale: "ko",
      });
    })().catch((e) => {
      if (!c.signal.aborted) set(e.message);
    });
    return () => {
      c.abort();
      clearTimeout(timer);
      script?.remove();
    };
  }, [enabled]);
  return (
    <div>
      {!enabled && (
        <button className="googlebtn" onClick={() => start(true)}>
          <img alt="" src="/brand/google-logo.webp" />
          Google 계정으로 계속
        </button>
      )}
      <div ref={node} />
      {status && <p role="alert">{status}</p>}
    </div>
  );
}
export function AuthPage({ route }) {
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
        <img className="authheart" src="/brand/blue-heart.webp" alt="" />
        <img className="authflower" src="/brand/green-flower.webp" alt="" />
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
              onCredential={async (t, s) => {
                await Auth.googleLogin(t, s);
                next();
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
