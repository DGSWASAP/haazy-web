import React, { useState } from "react";
import { ClipboardCheck, Flag, Megaphone, MessageSquare, UserRound } from "lucide-react";
import { Admin, Reviews } from "../data";
import { BASE_URL } from "../constants/api";
import { submitCharge } from "../services/pointCharge";
import { getSession } from "../services/session";
import { Action, Extras, Field, Form, Link, Row, Title, fmt, useApp } from "./common";
import { Menu, PageList, Simple, Tickets } from "./account";
import { Opinions } from "./workflow";

const adminMenu = [
  ["/admin/users", "회원 · 포인트 관리", UserRound],
  ["/admin/reports", "신고 처리", Flag],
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
  if (kind === "users") return <UsersAdmin />;
  if (kind === "inquiries" || kind === "reports")
    return <Tickets kind={kind} id={id} admin />;
  if (kind === "reviews")
    return (
      <>
        <Title title="심부름 검토" back="/admin" />
        <PageList
          load={Reviews.listErrandReviews}
          render={(x, reload) => (
            <div className="article">
              <Link to={"/errands/" + x.errandId}>{x.title}</Link>
              <p>{x.cause === "TIMEOUT" ? "응답 기한 경과" : "이견 접수"}</p>
              <Opinions id={x.errandId} action={x.actionId} />
              <Form
                label="판정 확정"
                onSave={async (d) => {
                  if (confirm("이 판정으로 심부름을 종결할까요?")) {
                    await Reviews.resolveErrandReview(x.actionId, d);
                    reload();
                  }
                }}
              >
                <Field
                  name="decision"
                  label="판정"
                  options={[
                    ["COMPLETE", "완료"],
                    ["CANCEL", "취소"],
                  ]}
                />
                <Field name="reason" label="판정 사유" type="textarea" />
              </Form>
            </div>
          )}
        />
      </>
    );
  return <p>관리 메뉴를 확인해주세요.</p>;
}
const grades = ["BRONZE", "SILVER", "GOLD", "VIP", "ADMIN"];
function UsersAdmin() {
  const [results, set] = useState([]),
    [who, pick] = useState(null),
    { announce } = useApp();
  return (
    <Simple title="회원 · 포인트 관리" back="/admin">
      <Form
        label="회원 검색"
        onSave={async (d) => {
          set(await Admin.searchUsers(d.email));
          pick(null);
        }}
      >
        <Field name="email" label="이메일 검색어" minLength={2} />
      </Form>
      {results.map((r) => (
        <Row key={r.id} title={r.name} meta={r.email}>
          <Action fn={async () => pick(await Admin.getUser(r.email))}>
            회원 선택
          </Action>
        </Row>
      ))}
      {who && (
        <div className="inset" key={who.id}>
          <strong>{who.email}</strong>
          <Form
            onSave={async (d) => {
              pick(await Admin.updateUser(who.email, d));
              announce("회원 정보를 저장했어요.");
            }}
          >
            <Field label="이름" name="name" value={who.name} />
            <Field label="닉네임" name="nickname" value={who.nickname} />
            <Field
              label="등급"
              name="grade"
              options={grades}
              value={who.grade}
            />
          </Form>
          <Charge key={who.id} who={who} />
          <Action
            ask={"회원을 삭제할까요? " + who.email}
            kind="danger"
            fn={async () => {
              await Admin.deleteUser(who.email);
              pick(null);
              set([]);
            }}
          >
            회원 삭제
          </Action>
        </div>
      )}
      <Extras title="회원 생성">
        <Form
          label="회원 생성"
          onSave={async (d) => {
            pick(await Admin.createUser(d));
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
function Charge({ who }) {
  const { user, announce } = useApp();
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
    if (!confirm(who.nickname + "에게 " + fmt(amount) + " P를 충전할까요?"))
      return;
    await submitCharge({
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
    announce("충전을 완료했어요.");
  };
  return (
    <Form label="포인트 충전" onSave={save}>
      <Field
        name="amount"
        label="충전 포인트"
        type="number"
        min={1}
        max={Admin.MAX_POINT_CHARGE}
      />
    </Form>
  );
}
