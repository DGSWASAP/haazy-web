import React, { useId, useLayoutEffect, useRef, useState } from "react";
import { E } from "../data";
import { getErrandStatusLabel } from "../constants/errands";
import { isTemporaryReadError } from "../services/listCache";
import {
  Section,
  Result,
  Empty,
  Row,
  useData,
  useApp,
  Form,
  Field,
  Action,
  Pager,
  useBoardPaging,
  useRequestKey,
  useTask,
  Extras,
} from "./common";

const changedWorkflow = new Set([
  "ERRAND_STATE_CONFLICT",
  "ERRAND_REVIEW_REQUIRED",
  "ERRAND_ACTION_NOT_FOUND",
  "ERRAND_APPLICATION_NOT_FOUND",
  "ERRAND_NO_MATCH_CANDIDATE",
]);

function RefreshPrompt({ after, children }) {
  const message = useId();
  const button = useRef(null);
  useLayoutEffect(() => {
    // Only restore focus lost when the submitted action became disabled.
    if (document.activeElement === document.body) button.current?.focus();
  }, []);
  return (
    <div role="alert" className="actions">
      <span id={message}>{children}</span>
      <button ref={button} aria-describedby={message} onClick={() => after(true)}>최신 상태 확인</button>
    </div>
  );
}

export function Workflow({ item, after, updating, setUpdating, headingRef }) {
  const [conflict, setConflict] = useState("");
  const { user } = useApp(),
    role = E.getErrandRole(item, user.id),
    owner = role === "requested",
    party = role !== null,
    id = item.id;
  if (item.status !== "MATCHING" && !party && user.grade !== "ADMIN") return null;
  // Completion, cancellation, selection and review all change the same errand.
  async function update(request, selecting = false) {
    if (updating || conflict) return;
    setUpdating("pending");
    try {
      await request();
      after();
    } catch (error) {
      if (changedWorkflow.has(error.data?.code)) {
        setConflict(error.message || "심부름의 최신 상태를 확인해주세요.");
      } else if (selecting && (error.status == null || error.status < 400 || isTemporaryReadError(error))) {
        setConflict("선정 결과를 확인하지 못했어요.");
      } else {
        setUpdating(null);
        throw error;
      }
      setUpdating("stale");
    }
  }
  return (
    <Section title="심부름 진행" headingRef={headingRef}>
      {conflict && <RefreshPrompt after={after}>{conflict}</RefreshPrompt>}
      <fieldset className="panel article" disabled={updating || !!conflict} aria-busy={updating}>
        {item.status === "MATCHING" &&
          (owner ? (
            <Applicants id={id} update={update} after={after} />
          ) : (
            <Apply id={id} update={update} />
          ))}
        {(party || user.grade === "ADMIN") && (
          <Actions id={id} party={party} update={update} />
        )}
      </fieldset>
    </Section>
  );
}
function Apply({ id, update }) {
  const key = useRequestKey(),
    mine = useData(async (s) => {
      for (let page = 0; ; page++) {
        const r = await E.listMyErrandApplications(
          { page, size: 50 },
          undefined,
          s,
        );
        const found = r.content.find(
          (x) => x.errandId === id && x.status === "APPLIED",
        );
        if (found || page + 1 >= r.totalPages) return found;
      }
    });
  return (
    <Result state={mine}>
      {(a) =>
        a ? (
          <Action
            ask="신청을 취소할까요?"
            fn={() => update(() => E.withdrawErrandApplication(id, a.id))}
          >
            신청 취소
          </Action>
        ) : (
          <Form
            label="도움 신청"
            onSave={(d) => update(() =>
              E.applyToErrand(id, {
                message: d.message,
                requestId: key.get(d.message.trim()),
              }),
            )}
          >
            <Field
              name="message"
              label="신청 메시지 (선택)"
              optional
              maxLength={500}
            />
          </Form>
        )
      }
    </Result>
  );
}
function Applicants({ id, update, after }) {
  const [page, set] = useState(0),
    selection = useTask(),
    s = useData(
      (sig) => E.listErrandApplications(id, { page, size: 20 }, undefined, sig),
      [page],
    );
  const [list, turn] = useBoardPaging(page, s.data?.page !== page, ({ page }) => set(page));
  const select = (question, request) => {
    if (!window.confirm(question)) return;
    selection.run(() => update(request, true));
  };
  return (
    <Result state={s}>
      {(r) => {
        const candidates = r.content.filter((x) => x.status === "APPLIED");
        const names = candidates.map((a) => a.applicantNickname || a.nickname || "");
        return (
          <div ref={list}>
            <h3 data-page-item tabIndex={-1}>신청자</h3>
            {selection.error && <RefreshPrompt after={after}>선정 결과를 확인하지 못했어요.</RefreshPrompt>}
            <fieldset disabled={selection.busy || !!selection.error}>
              {candidates.map((a, index) => {
                const name = names[index];
                const label = !name || names.indexOf(name) !== names.lastIndexOf(name)
                  ? `${name || "신청자"} · 신청 번호 ${a.id}`
                  : name;
                return (
                  <div key={a.id} className="row applicant">
                    <b id={"applicant-" + a.id}>{label}</b>
                    {a.message && <span>{a.message}</span>}
                    <button
                      aria-describedby={"applicant-" + a.id}
                      onClick={() => select("이 신청자를 수행자로 선정할까요?\n" + label,
                        () => E.selectErrandApplication(id, a.id))}
                    >
                      선정
                    </button>
                  </div>
                );
              })}
              {!candidates.length && <Empty>이 페이지에 선정할 수 있는 신청자가 없어요.</Empty>}
              <Pager page={page} set={turn} more={page + 1 < r.totalPages} />
              {candidates.length > 0 && (
                <button onClick={() => select("신청자 중 한 명을 무작위로 선정할까요?",
                  () => E.randomMatchErrand(id))}>
                  랜덤 매칭
                </button>
              )}
            </fieldset>
          </div>
        );
      }}
    </Result>
  );
}
function PendingAction({ action }) {
  const deadline = Date.parse(action.deadlineAt);
  return (
    <>
      {typeof action.reason === "string" && action.reason.trim() && (
        <p className="prose">요청 사유 · {action.reason}</p>
      )}
      {Number.isFinite(deadline) && (
        <p>응답 기한 · <time dateTime={action.deadlineAt}>
          {new Date(deadline).toLocaleString("ko-KR", {
            year: "numeric", month: "long", day: "numeric",
            hour: "numeric", minute: "2-digit", timeZoneName: "short",
          })}
        </time></p>
      )}
    </>
  );
}
function Actions({ id, party, update }) {
  const s = useData((sig) => E.getErrandWorkflow(id, undefined, sig)),
    [disagree, setDisagree] = useState(false),
    key = useRequestKey();
  return (
    <Result state={s}>
      {(w) => {
        const p = w.permissions,
          a = w.currentAction;
        return (
          <>
            <h3>{getErrandStatusLabel(w.workflowStatus)}</h3>
            {a?.status === "PENDING" && <PendingAction action={a} />}
            {p.canRequestCompletion && (
              <Action
                ask="완료를 요청할까요?"
                fn={() => update(() =>
                  E.requestErrandCompletion(id, {
                    requestId: key.get("complete"),
                  }),
                )}
              >
                완료 요청
              </Action>
            )}
            {p.canRequestCancellation && (
              <Extras title="취소 요청">
                <Form
                  label="취소 요청 보내기"
                  onSave={(d) => update(() =>
                    E.requestErrandCancellation(id, {
                      ...d,
                      requestId: key.get("cancel/" + d.reason.trim()),
                    }),
                  )}
                >
                  <Field name="reason" label="취소 사유" maxLength={1000} />
                </Form>
              </Extras>
            )}
            {p.canRespond && a?.status === "PENDING" && (
              <Form
                label="응답 보내기"
                onSave={(d) => update(() => E.respondToErrandAction(id, a.id, d))}
              >
                <Field
                  name="decision"
                  label="결정"
                  onChange={(event) => setDisagree(event.target.value === "DISAGREE")}
                  options={[
                    ["", "결정을 선택해주세요"],
                    ["AGREE", "동의"],
                    ["DISAGREE", "이견"],
                  ]}
                />
                <div hidden={!disagree}>
                  <Field name="reason" label="이견 사유" maxLength={1000} disabled={!disagree} />
                </div>
              </Form>
            )}
            {party && a?.status === "PENDING" &&
              ["COMPLETION_PENDING", "CANCELLATION_PENDING"].includes(
                w.workflowStatus,
              ) && (
                <Extras title="운영자 검토 요청">
                  <Form
                    label="검토 요청"
                    onSave={(d) => update(() => E.requestErrandReview(id, a.id, d))}
                  >
                    <Field name="reason" label="검토 사유" />
                  </Form>
                </Extras>
              )}
            {w.workflowStatus === "UNDER_REVIEW" && a && (
              <Opinions id={id} action={a.id} parties={w} write={p.canSubmitOpinion} />
            )}
          </>
        );
      }}
    </Result>
  );
}
function opinionAuthor(authorId, parties) {
  const id = String(authorId);
  if (/^[1-9]\d*$/.test(id)) {
    if (id === String(parties.requesterId)) return "요청자";
    if (id === String(parties.performerId)) return "수행자";
  }
  return "작성자 미확인";
}

export function Opinions({ id, action, parties, write, children }) {
  const [page, set] = useState(0),
    s = useData(
      (sig) =>
        E.listErrandActionOpinions(
          id,
          action,
          { page, size: 50 },
          undefined,
          sig,
        ),
      [page, id, action],
    ),
    key = useRequestKey();
  const [list, turn] = useBoardPaging(page, s.data?.page !== page, ({ page }) => set(page));
  return (
    <>
      <Result state={s}>
        {(r) => (
          <div className="opinions" ref={list}>
            {!r.content.length && <Empty>등록된 의견이 없어요.</Empty>}
            {r.content.map((x) => (
              <p key={x.id} className="prose" data-page-item tabIndex={-1}>
                <strong>{opinionAuthor(x.authorId, parties)}</strong> · <span>{x.content}</span>
              </p>
            ))}
            <Pager page={page} set={turn} more={page + 1 < r.totalPages} />
          </div>
        )}
      </Result>
      {children && <fieldset disabled={!s.data}>{children}</fieldset>}
      {write && (
        <Form
          label="의견 제출"
          resetOnSuccess
          onSave={async (d) => {
            await E.submitErrandActionOpinion(id, action, {
              ...d,
              requestId: key.get(d.content.trim()),
            });
            key.confirm(d.content.trim());
            s.reload();
          }}
        >
          <Field name="content" label="검토 의견" maxLength={2000} />
        </Form>
      )}
    </>
  );
}
