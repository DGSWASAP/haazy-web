import React, { useLayoutEffect, useRef, useState } from "react";
import { ChevronLeft } from "lucide-react";
import { E } from "../data";
import { getSession } from "../services/session";
import { recommendErrand, recruitingDetail } from "../services/errandRecommendation";
import { Link, fmt, useApp, useMediaQuery, useRequestKey } from "./common";
import { CapsuleMachine } from "./capsuleMachine";
import { capsules } from "./capsulePhysics";
import "./randomMatching.css";

function ResultPaper({ state, reset, apply }) {
  const { task, phase, error } = state;
  const busy = phase === "applying";
  const applied = phase === "applied";
  const title = useRef(null);
  const done = useRef(null);
  useLayoutEffect(() => {
    if (document.activeElement === document.body || document.activeElement.id === "main")
      (applied ? done.current : title.current)?.focus();
  }, [applied]);
  return (
    <div className="capsule-result">
      <div className="capsule-wings">
        <div className="capsule-paper">
          <h2 tabIndex={-1} ref={title}>{task.title}</h2>
          {task.content && <p>{task.content}</p>}
          <b>보상 {fmt(task.price)}P</b>
        </div>
      </div>
      {!busy && !applied && (
        <Link className="capsule-detail" to={"/errands/" + task.id} aria-label="심부름 상세 보기">
          상세 보기
        </Link>
      )}
      <p className="capsule-question" role="status">
        {applied ? "심부름을 신청했어요" : "이 심부름을 신청할까요?"}
      </p>
      <div className="capsule-actions">
        <button type="button" disabled={busy} onClick={() => reset()}>다시 뽑기</button>
        {applied ? (
          <Link ref={done} to={"/errands/" + task.id}>완료</Link>
        ) : (
          <button
            type="button"
            aria-label="심부름 신청하기"
            aria-disabled={busy}
            onClick={apply}
          >
            {busy ? "신청 중…" : "신청하기"}
          </button>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

export default function RandomMatching() {
  const { user } = useApp();
  const reducedMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
  const keys = useRequestKey();
  const current = useRef(null);
  const [state, setState] = useState({ phase: "idle" });
  const { phase, animation, task } = state;
  const drawButton = useRef(null);

  useLayoutEffect(() => () => current.current?.controller.abort(), []);
  useLayoutEffect(() => {
    if (phase === "idle" && document.activeElement === document.body)
      drawButton.current?.focus();
  }, [phase]);

  function reset(message, failed = false) {
    current.current?.controller.abort();
    current.current = null;
    setState({ phase: "idle", message, failed });
  }

  // Bind every read and the optional application to the login that drew it.
  function tokenFor(attempt) {
    const session = getSession();
    if (!session || session.revision !== attempt.revision)
      throw Error("로그인이 변경됐어요. 다시 뽑아주세요.");
    return session.accessToken;
  }

  async function reveal(attempt) {
    const { signal } = attempt.controller;
    if (signal.aborted || attempt.revealing) return;
    attempt.revealing = true;
    // Leave the last frame in place until the fresh detail arrives.
    setState(previous => ({ phase: "checking", animation: previous.animation }));
    try {
      const latest = await recruitingDetail(attempt.item, tokenFor(attempt), signal);
      if (signal.aborted) return;
      if (!latest) return reset("추천한 심부름의 모집이 끝났어요. 다시 뽑아주세요.");
      setState({ phase: "result", task: latest });
    } catch (error) {
      if (!signal.aborted) reset(error.message || "추천한 심부름을 확인하지 못했어요.", true);
    }
  }

  async function draw(pull = 0) {
    if (current.current) return;
    const attempt = { controller: new AbortController(), revision: getSession()?.revision };
    const { signal } = attempt.controller;
    current.current = attempt;
    setState({ phase: "loading" });
    try {
      attempt.item = await recommendErrand(user.id, tokenFor(attempt), signal);
      if (signal.aborted) return;
      if (!attempt.item) return reset("지금 신청할 수 있는 심부름이 없어요.");
      if (reducedMotion) return reveal(attempt);
      setState({
        phase: "drawing",
        animation: {
          seed: Date.now() % 1000000,
          selected: Math.floor(Math.random() * capsules.length),
          pull,
          finish: () => reveal(attempt),
        },
      });
    } catch (error) {
      if (!signal.aborted) reset(error.message || "심부름을 불러오지 못했어요. 다시 시도해 주세요.", true);
    }
  }

  async function apply() {
    const attempt = current.current;
    if (!attempt || attempt.applying || phase !== "result") return;
    attempt.applying = true;
    setState({ phase: "applying", task });
    const { signal } = attempt.controller;
    try {
      const response = await E.applyToErrand(
        task.id, { requestId: keys.get(task.id) }, tokenFor(attempt), signal,
      );
      if (signal.aborted) return;
      if (response.errandId !== task.id || response.status !== "APPLIED")
        throw Error("심부름 신청 결과를 확인하지 못했어요.");
      keys.confirm(task.id);
      setState({ phase: "applied", task });
    } catch (error) {
      if (signal.aborted) return;
      if (error.status === 404 || error.data?.code === "ERRAND_STATE_CONFLICT")
        return reset("추천한 심부름의 모집이 끝났어요. 다시 뽑아주세요.");
      attempt.applying = false;
      setState({ phase: "result", task, error: error.message || "신청하지 못했어요. 다시 시도해 주세요." });
    }
  }

  return (
    <section className="random-matching" aria-labelledby="matching-title">
      <div className="capsule-stage">
        <header>
          <Link to="/" returnToList><ChevronLeft size={16} />홈</Link>
          <h1 id="matching-title">랜덤 매칭</h1>
        </header>
        {/* Keep the idle layout in the same grid cell as the result. The
            placeholder preserves the SVG ratio without running the machine. */}
        <div className="capsule-scene" inert={!!task}>
          <h2>오늘은 어떤 일을<br />하게 될까요?</h2>
          {task ? <div className="capsule-machine" /> : (
            <CapsuleMachine
              animation={animation}
              checking={phase === "checking"}
              disabled={phase !== "idle"}
              reducedMotion={reducedMotion}
              draw={draw}
            />
          )}
          <button
            key={task ? "placeholder" : "draw"}
            type="button"
            className="capsule-draw"
            ref={drawButton}
            aria-disabled={phase === "loading" || phase === "checking"}
            onClick={() => phase === "drawing" ? animation.finish() : draw()}
          >
            {phase === "loading" ? "심부름 찾는 중…" : phase === "checking" ? "모집 상태 확인 중…" :
              animation ? "결과 바로 보기" : "레버를 눌러 랜덤 뽑기"}
          </button>
          <p className="capsule-message" role={state.failed ? "alert" : "status"}>
            {state.message || (phase === "drawing" && "캡슐을 뽑고 있어요.")}
          </p>
        </div>
        {task && <ResultPaper state={state} reset={reset} apply={apply} />}
      </div>
    </section>
  );
}
