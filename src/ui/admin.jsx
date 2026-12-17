import React, { useRef, useState } from "react";
import { ClipboardCheck, Flag, Megaphone, MessageSquare, UserRound } from "lucide-react";
import { Admin, Reviews } from "../data";
import { BASE_URL } from "../constants/api";
import { submitCharge } from "../services/pointCharge";
import { getSession } from "../services/session";
import { isTemporaryReadError } from "../services/listCache";
import { Action, Empty, Extras, Field, Form, Link, Row, Title, fmt, useApp, useRequestScope } from "./common";
import { Menu, PageList, Simple, Tickets } from "./account";
import { Opinions } from "./workflow";
import { ReportConversation } from "./reportConversation";

const AdminPostHistory = React.lazy(() => import("./adminPostHistory"));

const adminMenu = [
  ["/admin/users", "회원 · 포인트 관리", UserRound],
  ["/admin/reports", "신고 처리", Flag],
  ["/admin/post-history", "게시글 조치 내역", ClipboardCheck],
  ["/admin/inquiries", "문의 처리", MessageSquare],
  ["/admin/reviews", "심부름 검토", ClipboardCheck],
  ["/notices", "공지 관리", Megaphone],
];

export function AdminPages({ parts: [_, kind, id] }) {
  if (!kind)
    return (
      <>
        <Title title="운영 관리" />
        <Menu items={adminMenu} />
      </>
    );
  if (kind === "post-history") return <AdminPostHistory key={id} postId={id} />;
  if (kind === "users") return <UsersAdmin />;
  if (kind === "inquiries" || kind === "reports")
    return <Tickets kind={kind} id={id} admin Conversation={ReportConversation} />;
  if (kind === "reviews") return <ReviewQueue />;
  return <p>관리 메뉴를 확인해주세요.</p>;
}
function ReviewQueue() {
  const [result, setResult] = useState("");
  return (
    <>
      <Title title="심부름 검토" back="/admin" />
      <div role="status">{result}</div>
      <PageList
        keepOnReload
        load={Reviews.listErrandReviews}
        render={(item, reload) => (
          <ReviewItem
            item={item}
            onFinish={(message) => {
              setResult(`「${item.title}」 · ${message}`);
              reload();
            }}
          />
        )}
      />
    </>
  );
}
function ReviewItem({ item, onFinish }) {
  const { user } = useApp();
  const [requested, request] = useState(false);
  const [finished, setFinished] = useState("");
  const [unconfirmed, setUnconfirmed] = useState(null);
  const latest = useRef(item);
  latest.current = item;
  const party = [item.requesterId, item.performerId].some((id) => id != null && String(id) === String(user.id));
  const kind = item.kind === "COMPLETION" ? "완료 요청" : "취소 요청";
  function recheck() {
    // A failed refresh retains the same item and must not reopen the decision.
    setUnconfirmed(latest.current);
    onFinish("판정 결과를 확인하지 못했어요. 최신 검토 목록을 확인해 주세요.");
  }
  async function resolve(data) {
    const decision = data.decision === "COMPLETE" ? "완료" : "취소";
    if (!confirm(`「${item.title}」 · ${kind}\n‘${decision}’ 판정을 확정하고 심부름을 종결할까요?`)) return;
    let message;
    try {
      const result = await Reviews.resolveErrandReview(item.actionId, data);
      if (result.errandId !== item.errandId) return recheck();
      message = `‘${decision}’ 판정을 확정했어요.`;
    } catch (error) {
      if (error.code === "UNCONFIRMED_REVIEW" || isTemporaryReadError(error) ||
          (error.status >= 200 && error.status < 300)) return recheck();
      if (!["ERRAND_STATE_CONFLICT", "ERRAND_ACTION_NOT_FOUND"].includes(error.data?.code)) throw error;
      message = "검토 상태가 바뀌어 판정을 저장하지 못했어요. 최신 목록을 확인해 주세요.";
    }
    // The list can be slow or unavailable. Never resubmit a concluded action.
    setFinished(message);
    onFinish(message);
  }
  return (
    <div className="article">
      <Link to={"/errands/" + item.errandId}>{item.title}</Link>
      <p>{kind} · {item.cause === "TIMEOUT" ? "응답 기한 경과" : "이견 접수"}</p>
      {party && <p>직접 참여한 심부름은 다른 운영자가 판정해야 해요.</p>}
      {finished ? <p>{finished}</p> : (
        <details className="extra" onToggle={(e) => { if (e.currentTarget.open) request(true); }}>
          <summary>
            {party ? "의견 확인" : "의견 확인 및 판정"}
            <span className="sr"> · {item.title} · {kind}</span>
          </summary>
          {requested && (
            <div>
              <Opinions id={item.errandId} action={item.actionId} parties={item}>
                {!party && (
                  <Form label="판정 확정" onSave={resolve} disabled={unconfirmed === item}>
                    <Field
                      name="decision"
                      label="판정"
                      options={[
                        ["", "판정을 선택하세요"],
                        ["COMPLETE", "완료"],
                        ["CANCEL", "취소"],
                      ]}
                    />
                    <Field name="reason" label="판정 사유" type="textarea" maxLength={2000} />
                  </Form>
                )}
              </Opinions>
            </div>
          )}
        </details>
      )}
    </div>
  );
}
const grades = ["BRONZE", "SILVER", "GOLD", "VIP", "ADMIN"];
function matchingMember(expected, member) {
  if (expected.id !== member.id)
    throw Object.assign(Error("회원 번호가 일치하지 않아요. 다시 검색해주세요."), {
      code: "INVALID_ADMIN_USER_RESPONSE",
    });
  return member;
}
function UsersAdmin() {
  const [results, setResults] = useState(null),
    [who, pick] = useState(null),
    [writing, setWriting] = useState([]),
    selection = useRequestScope(),
    { announce } = useApp();

  // Only the latest search or selection may open a member's controls.
  function beginSelection() {
    pick(null);
    return selection.start();
  }
  async function read(load, apply) {
    const signal = beginSelection();
    try {
      const value = await load(signal);
      if (!signal.aborted) apply(value);
    } catch (error) {
      if (!signal.aborted) throw error;
    }
  }
  // Reselecting or searching again remounts the member form. Keep pending
  // writes at the list level so another member can still be opened.
  async function run(task) {
    const id = who.id;
    if (writing.includes(id)) return false;
    setWriting((ids) => [...ids, id]);
    try {
      return await task();
    } finally {
      setWriting((ids) => ids.filter((value) => value !== id));
    }
  }
  async function update(data) {
    const signal = selection.start();
    const saved = matchingMember(who, await Admin.updateUser(who.email, data));
    setResults((rows) => rows?.map((row) =>
      row.id === saved.id ? { ...row, name: saved.name } : row,
    ) ?? null);
    if (signal.aborted) return;
    pick(saved);
    announce("회원 정보를 저장했어요.");
  }
  async function remove() {
    const signal = selection.start();
    await Admin.deleteUser(who.email);
    setResults((rows) => rows?.filter((row) => row.id !== who.id) ?? null);
    if (!signal.aborted) pick(null);
  }
  return (
    <Simple title="회원 · 포인트 관리" back="/admin">
      <Form
        label="회원 검색"
        onSave={(d) => {
          setResults(null);
          return read((signal) => Admin.searchUsers(d.email, undefined, signal), setResults);
        }}
      >
        <Field name="email" label="이메일 검색어" minLength={2} maxLength={254} />
      </Form>
      {results?.length === 0 && <Empty>검색 결과가 없어요.</Empty>}
      {results?.map((r) => (
        <Row key={r.id} title={r.name} meta={<span id={"member-email-" + r.id}>{r.email}</span>}>
          <Action
            aria-describedby={"member-email-" + r.id}
            aria-current={who?.id === r.id ? "true" : undefined}
            disabled={writing.includes(r.id)}
            fn={() => read(
              (signal) => Admin.getUser(r.email, undefined, signal),
              (member) => pick(matchingMember(r, member)),
            )}
          >
            회원 선택
          </Action>
        </Row>
      ))}
      {who && <MemberControls key={who.id} who={who} update={update} remove={remove}
        busy={writing.includes(who.id)} run={run} />}
      <Extras title="회원 생성">
        <Form
          label="회원 생성"
          resetOnSuccess
          onSave={async (d) => {
            const signal = beginSelection();
            const created = await Admin.createUser(d);
            if (signal.aborted) return;
            setResults(null);
            pick(created);
            announce("회원을 생성했어요.");
          }}
        >
          <Field name="email" type="email" label="학교 이메일" />
          <Field
            name="password"
            type="password"
            autoComplete="new-password"
            label="초기 비밀번호"
          />
          <Field name="name" label="이름" />
          <Field name="nickname" label="닉네임" />
          <Field name="grade" label="등급" options={grades} />
        </Form>
      </Extras>
    </Simple>
  );
}
function MemberControls({ who, update, remove, busy, run }) {
  const [stale, setStale] = useState(false);
  const { user } = useApp();
  const self = who.id === user.id || who.email.toLowerCase() === user.email.toLowerCase();
  async function save(data) {
    try {
      await update(data);
    } catch (error) {
      if (error.code === "INVALID_ADMIN_USER_RESPONSE") setStale(true);
      throw error;
    }
  }
  return (
    <fieldset className="inset" disabled={busy || stale}>
      <strong>{who.email} · 회원 ID {who.id}</strong>
      <Form onSave={(data) => run(() => save(data))}>
        <Field label="이름" name="name" value={who.name} />
        <Field label="닉네임" name="nickname" value={who.nickname} />
        <Field label="등급" name="grade" options={grades} value={who.grade} />
      </Form>
      <Charge who={who} run={run} />
      <Action
        ask={"회원을 삭제할까요? " + who.email}
        disabled={self}
        aria-describedby={self ? "self-delete-reason" : undefined}
        feedback={self && <small id="self-delete-reason">회원 관리에서는 본인 계정을 삭제할 수 없어요.</small>}
        kind="danger"
        fn={() => run(remove)}
      >
        회원 삭제
      </Action>
    </fieldset>
  );
}
function Charge({ who, run }) {
  const { user, announce } = useApp();
  const [receipt, setReceipt] = useState("");
  const save = async (d) => {
    const amount = Number(d.amount),
      snapshot = getSession();
    if (
      !snapshot ||
      !Number.isSafeInteger(amount) ||
      amount < 1 ||
      amount > Admin.MAX_POINT_CHARGE
    )
      throw Error("충전 금액과 계정을 확인해주세요.");
    const recipient = `${who.nickname} (회원 ID ${who.id})`;
    if (!confirm(`${recipient}\n${who.email}\n${fmt(amount)} P를 충전할까요?`))
      return false;
    const result = await submitCharge({
      origin: BASE_URL,
      admin: user.id,
      recipient: who.id,
      amount,
      current: () => getSession()?.revision === snapshot.revision,
      submit: (requestId) =>
        Admin.chargeUserPoints(
          who.id,
          { amount, requestId },
          snapshot.accessToken,
        ),
    });
    const message = recipient + "에게 " + fmt(amount) + " P 충전을 완료했어요.";
    setReceipt(result.cleanupFailed ? message : "");
    announce(result.cleanupFailed ? "" : message);
  };
  return (
    <>
      <Form label="포인트 충전" onSave={(d) => run(() => save(d))} resetOnSuccess>
        <Field
          name="amount"
          label="충전 포인트"
          type="number"
          min={1}
          max={Admin.MAX_POINT_CHARGE}
        />
      </Form>
      {receipt && (
        <p role="status">
          {receipt} 재시도 기록을 지우지 못해 같은 금액을 다시 보내면 이전 요청으로 처리될 수 있어요.
          추가 충전 전 거래 내역을 확인해 주세요.
        </p>
      )}
    </>
  );
}
