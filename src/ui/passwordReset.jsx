import React, { useEffect, useRef, useState } from "react";
import { Auth } from "../data";
import { validateNewPassword } from "../constants/password";
import { Feedback, Field, Link, useTask } from "./common";

function resetError(error, confirming) {
  if (error.status === 429) return "요청이 많습니다. 잠시 후 다시 시도해주세요.";
  if (confirming && error.data?.code === "INVALID_PASSWORD_RESET_CODE") {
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
  const [complete, setComplete] = useState(false);
  const [retryAt, setRetryAt] = useState(0);
  const [seconds, setSeconds] = useState(0);
  const task = useTask();
  const request = useRef(null);
  const form = useRef(null);

  useEffect(() => {
    function leavePage() {
      request.current?.abort();
      form.current?.reset();
      setEmail("");
      setDraftEmail("");
      setResent(false);
      setComplete(false);
      setRetryAt(0);
      setSeconds(0);
    }
    window.addEventListener("pagehide", leavePage);
    return () => {
      request.current?.abort();
      window.removeEventListener("pagehide", leavePage);
    };
  }, []);

  useEffect(() => {
    if (!retryAt) return;
    const timer = setInterval(() => {
      const remaining = Math.max(0, Math.ceil((retryAt - Date.now()) / 1000));
      setSeconds(remaining);
      if (!remaining) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [retryAt]);

  // Send, resend and confirm share a submission lock. Never display raw
  // backend messages on this public account-recovery screen.
  function submit(action, data) {
    task.run(async () => {
      const confirming = action === "confirm";
      const address = email || data.get("email").trim().toLowerCase();
      if (address.length > 254 || !/^[^@\s]+@dgsw\.hs\.kr$/.test(address)) {
        throw Error("학교 이메일 주소(@dgsw.hs.kr)를 입력해주세요.");
      }
      let code, password;
      if (confirming) {
        code = data.get("code").trim().toLowerCase();
        if (!/^[0-9a-f]{32}$/.test(code)) throw Error("메일의 32자리 16진수 코드를 입력해주세요.");
        password = data.get("newPassword");
        validateNewPassword(password);
        if (password !== data.get("confirm")) throw Error("새 비밀번호가 서로 다릅니다.");
      } else if (Date.now() < retryAt) {
        return;
      }
      const controller = new AbortController();
      request.current = controller;
      try {
        if (confirming) await Auth.confirmPasswordReset(address, code, password, controller.signal);
        else await Auth.sendPasswordReset(address, controller.signal);
      } catch (error) {
        if (!controller.signal.aborted) throw Error(resetError(error, confirming));
        return;
      } finally {
        request.current = null;
      }
      if (controller.signal.aborted) return;
      if (confirming) {
        form.current.reset();
        setEmail("");
        setRetryAt(0);
        setComplete(true);
      } else {
        if (email) {
          form.current.elements.code.value = "";
          setResent(true);
        }
        setEmail(address);
        setDraftEmail("");
        setSeconds(60);
        setRetryAt(Date.now() + 60000);
      }
    });
  }

  return <>
    {complete ? <p role="status">비밀번호를 변경했습니다. 새 비밀번호로 로그인해주세요.</p> : (
      <form key={email ? "confirm" : "send"} ref={form} className="form" method="post" autoComplete="off"
        onSubmit={event => {
          event.preventDefault();
          submit(email ? "confirm" : "send", new FormData(event.currentTarget));
        }}>
        <fieldset disabled={task.busy}>
          {email ? <>
            <p role="status">{resent ? "재전송을 요청했습니다." : "코드를 요청했습니다."} 가입된 학교 이메일이면 재설정 코드를 보냅니다. 가장 최근 코드의 유효 시간은 발급 후 10분입니다.</p>
            <p id="reset-code-email">요청한 이메일 · {email}</p>
            <button type="button" onClick={() => {
              setDraftEmail(email);
              setEmail("");
              setResent(false);
              task.setError("");
            }}>이메일 다시 입력</button>
            <Field name="code" label="재설정 코드" autoFocus aria-describedby="reset-code-email"
              autoComplete="one-time-code" autoCapitalize="none"
              spellCheck={false} placeholder="메일의 32자리 코드" />
            <button type="button" disabled={seconds > 0} onClick={() => submit("resend")}>
              {seconds ? `코드 다시 보내기 (${seconds}초)` : "코드 다시 보내기"}
            </button>
            <Field name="newPassword" label="새 비밀번호" type="password" autoComplete="new-password"
              aria-describedby="reset-password-rule" />
            <small id="reset-password-rule">영문·숫자·특수문자 포함 8~72자, UTF-8 최대 72바이트</small>
            <Field name="confirm" label="새 비밀번호 확인" type="password" autoComplete="new-password" />
          </> : <>
            <p>학교 이메일로 비밀번호 재설정 코드를 요청하세요.</p>
            <Field name="email" label="학교 이메일" type="email" autoComplete="email"
              value={draftEmail} autoFocus={Boolean(draftEmail)} maxLength={254} placeholder="name@dgsw.hs.kr" />
          </>}
          <Feedback task={task} />
          <button className="primary" type="submit" disabled={!email && seconds > 0}>
            {task.busy ? "처리 중…" : email ? "비밀번호 변경" : seconds ? `재설정 코드 요청 (${seconds}초)` : "재설정 코드 요청"}
          </button>
        </fieldset>
      </form>
    )}
    <p className="joinline"><Link to="/login">로그인으로 돌아가기</Link></p>
  </>;
}
