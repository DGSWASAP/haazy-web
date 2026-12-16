import React, { useEffect, useRef, useState } from "react";
import { Auth } from "../data";
import { validateNewPassword } from "../constants/password";
import { Feedback, Field, Link, useTask } from "./common";

const pendingLabels = {
  send: "코드 요청 중…",
  resend: "코드 다시 보내는 중…",
  verify: "코드 확인 중…",
  complete: "비밀번호 변경 중…",
};
const expiredMessage = "비밀번호 변경 시간이 만료되었거나 요청이 유효하지 않습니다. 코드를 다시 요청해주세요.";

function resetError(error) {
  if (error.status === 429) return "요청이 많습니다. 잠시 후 다시 시도해주세요.";
  if (error.data?.code === "INVALID_PASSWORD_RESET_CODE") {
    return "코드가 일치하지 않거나 만료되었습니다. 가장 최근 메일의 코드를 확인해주세요.";
  }
  if (error.status === 400) return "입력한 내용을 확인하고 다시 시도해주세요.";
  if (error.status === 0) return "서버 응답을 확인하지 못했습니다. 연결 상태를 확인하고 다시 시도해주세요.";
  return "요청을 처리하지 못했습니다. 잠시 후 다시 시도해주세요.";
}

export function PasswordReset() {
  const [email, setEmail] = useState("");
  const [draftEmail, setDraftEmail] = useState("");
  const [resent, setResent] = useState(false);
  const [proof, setProof] = useState(null);
  const [complete, setComplete] = useState(false);
  const [retryAt, setRetryAt] = useState(0);
  const [seconds, setSeconds] = useState(0);
  const task = useTask();
  const request = useRef(null);
  const form = useRef(null);
  const loginLink = useRef(null);
  const [pending, setPending] = useState(null);
  const step = proof ? "complete" : email ? "verify" : "send";

  useEffect(() => {
    function leavePage() {
      request.current?.abort();
      form.current?.reset();
      setProof(null);
      setEmail("");
      setDraftEmail("");
      setResent(false);
      setComplete(false);
      setRetryAt(0);
      setSeconds(0);
      task.setError("");
    }
    window.addEventListener("pagehide", leavePage);
    return () => {
      request.current?.abort();
      window.removeEventListener("pagehide", leavePage);
    };
  }, [task.setError]);

  useEffect(() => {
    if (!retryAt) return;
    const timer = setInterval(() => {
      const remaining = Math.max(0, Math.ceil((retryAt - Date.now()) / 1000));
      setSeconds(remaining);
      if (!remaining) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [retryAt]);

  useEffect(() => {
    if (!proof || task.busy) return;
    const timer = setTimeout(() => {
      setProof(null);
      task.setError(expiredMessage);
    }, Math.max(0, proof.expires - Date.now()));
    return () => clearTimeout(timer);
  }, [proof, task.busy, task.setError]);

  useEffect(() => {
    if (task.busy) return;
    if (complete) loginLink.current?.focus();
    else if (step === "verify") form.current?.elements.code.focus();
    else if (step === "complete") form.current?.elements.newPassword.focus();
    else if (task.error) form.current?.elements.email.focus();
  }, [task.busy, step, complete, task.error]);

  function submit(action, data) {
    task.run(async () => {
      const address = email || data.get("email").trim().toLowerCase();
      if (address.length > 254 || !/^[^@\s]+@dgsw\.hs\.kr$/.test(address)) {
        throw Error("학교 이메일 주소(@dgsw.hs.kr)를 입력해주세요.");
      }
      if (action === "verify") {
        if (!/^[0-9]{6}$/.test(data.get("code"))) throw Error("메일의 숫자 6자리를 입력해주세요.");
      } else if (action === "complete") {
        if (Date.now() >= proof.expires) {
          setProof(null);
          throw Error(expiredMessage);
        }
        validateNewPassword(data.get("newPassword"));
        if (data.get("newPassword") !== data.get("confirm")) throw Error("새 비밀번호가 서로 다릅니다.");
      } else if (Date.now() < retryAt) return;

      setPending(action);
      const controller = new AbortController();
      request.current = controller;
      const { signal } = controller;
      try {
        if (action === "verify") {
          const result = await Auth.verifyPasswordReset(address, data.get("code"), signal);
          if (signal.aborted) return;
          if (typeof result?.resetToken !== "string" || !/^[A-Za-z0-9_-]{43}$/.test(result.resetToken) ||
              !Number.isInteger(result.expiresIn) || result.expiresIn <= 0) {
            throw Error();
          }
          setProof({
            token: result.resetToken,
            expires: Date.now() + result.expiresIn * 1000,
            minutes: Math.ceil(result.expiresIn / 60),
          });
        } else if (action === "complete") {
          await Auth.completePasswordReset(address, proof.token, data.get("newPassword"), signal);
          if (signal.aborted) return;
          form.current.reset();
          setProof(null);
          setEmail("");
          setRetryAt(0);
          setComplete(true);
        } else {
          await Auth.sendPasswordReset(address, signal);
          if (signal.aborted) return;
          // Only an accepted resend replaces the current verification step.
          if (email) form.current.reset();
          setProof(null);
          setResent(Boolean(email));
          setEmail(address);
          setDraftEmail("");
          setSeconds(60);
          setRetryAt(Date.now() + 60000);
        }
      } catch (error) {
        if (signal.aborted) return;
        if (action === "complete" && error.data?.code === "INVALID_PASSWORD_RESET_CODE") {
          setProof(null);
          throw Error(expiredMessage);
        }
        throw Error(resetError(error));
      } finally {
        request.current = null;
        setPending(null);
      }
    });
  }

  return <>
    {complete ? <p role="status">비밀번호를 변경했습니다. 새 비밀번호로 로그인해주세요.</p> : (
      <form key={step} ref={form} className="form" method="post" autoComplete="off"
        onSubmit={event => {
          event.preventDefault();
          submit(step, new FormData(event.currentTarget));
        }}>
        <fieldset disabled={task.busy} aria-busy={task.busy}>
          {email ? <>
            <p role="status">{proof ? `코드가 확인되었습니다. ${proof.minutes}분 안에 새 비밀번호를 설정해주세요.` :
              <>{resent ? "재전송을 요청했습니다." : "코드를 요청했습니다."} 가입된 학교 이메일이면 재설정 코드를 보냅니다. 가장 최근 코드의 유효 시간은 발급 후 10분입니다.</>}</p>
            <p id="reset-code-email">요청한 이메일 · {email}</p>
            {proof ? <>
              <Field name="newPassword" label="새 비밀번호" type="password" autoComplete="new-password"
                aria-describedby="reset-password-rule" />
              <small id="reset-password-rule">영문·숫자·특수문자 포함 8~72자, UTF-8 최대 72바이트</small>
              <Field name="confirm" label="새 비밀번호 확인" type="password" autoComplete="new-password" />
            </> : (
              <Field name="code" label="재설정 코드" aria-describedby="reset-code-email"
                inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code"
                onInput={event => { event.currentTarget.value = event.currentTarget.value.replace(/[^0-9]/g, ""); }}
                placeholder="메일의 숫자 6자리" />
            )}
          </> : <>
            <p>학교 이메일로 비밀번호 재설정 코드를 요청하세요.</p>
            <Field name="email" label="학교 이메일" type="email" autoComplete="email"
              value={draftEmail} autoFocus={Boolean(draftEmail)} maxLength={254} placeholder="name@dgsw.hs.kr" />
          </>}
          <Feedback task={task} />
          <button className="primary" type="submit" disabled={!email && seconds > 0}>
            {pending ? pendingLabels[pending] : proof ? "비밀번호 변경" : email ? "코드 확인" :
              seconds ? `재설정 코드 요청 (${seconds}초)` : "재설정 코드 요청"}
          </button>
          {email && <>
            <button type="button" disabled={seconds > 0} onClick={() => submit("resend")}>
              {seconds ? `코드 다시 보내기 (${seconds}초)` : "코드 다시 보내기"}
            </button>
            <button type="button" onClick={() => {
              setProof(null);
              setDraftEmail(email);
              setEmail("");
              setResent(false);
              task.setError("");
            }}>이메일 다시 입력</button>
          </>}
        </fieldset>
      </form>
    )}
    <p className="joinline"><Link ref={loginLink} to="/login">로그인으로 돌아가기</Link></p>
  </>;
}
