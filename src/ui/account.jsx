import React, { useEffect, useRef, useState } from "react";
import {
  UserRound,
  Coins,
  Receipt,
  BookOpen,
  HandHelping,
  Bell,
  ShieldCheck,
  MessageSquare,
  Lock,
  LogOut,
  Settings as Cog,
  Megaphone,
  ClipboardCheck,
  Flag,
  UserMinus,
  IdCard,
} from "lucide-react";
import {
  Me,
  E,
  Auth,
  Chat,
  Inbox,
  Settings,
  Notices,
  Guides,
  Member,
  Safety,
  Leave,
  Reviews,
  Support,
  Admin,
} from "../data";
import {
  Title,
  Section,
  Link,
  Row,
  useData,
  useListData,
  useBoardView,
  Result,
  Empty,
  Pager,
  Field,
  Form,
  Action,
  go,
  useApp,
  Extras,
  useRequestKey,
  useTask,
  Feedback,
  fmt,
  date,
} from "./common";
import { BASE_URL } from "../constants/api";
import { getSession } from "../services/session";
import { submitCharge } from "../services/pointCharge";
import { Google } from "./auth";
import { PostRow } from "./home";
import { Opinions } from "./workflow";
import { signOut } from "../services/session";
const menus = {
  me: [
    ["/me/edit", "프로필 수정", IdCard],
    ["/me/points", "내 포인트", Coins],
    ["/me/posts", "내 게시글", BookOpen],
    ["/me/errands", "내 심부름", HandHelping],
    ["/me/inquiries", "내 문의", MessageSquare],
    ["/me/reports", "내 신고", Flag],
    ["/me/blocks", "차단 관리", UserMinus],
    ["/settings", "계정 설정", Cog],
  ],
  settings: [
    ["/settings/notifications", "알림 설정", Bell],
    ["/settings/google", "Google 계정 연결", UserRound],
    ["/settings/password", "비밀번호 변경", Lock],
    ["/settings/withdraw", "회원 탈퇴", UserMinus],
    ["/guides", "이용 안내", BookOpen],
  ],
  admin: [
    ["/admin/users", "회원 · 포인트 관리", UserRound],
    ["/admin/reports", "신고 처리", Flag],
    ["/admin/inquiries", "문의 처리", MessageSquare],
    ["/admin/reviews", "심부름 검토", ClipboardCheck],
    ["/notices", "공지 관리", Megaphone],
  ],
};
function Menu({ items }) {
  return (
    <div className="menucards">
      {items.map(([to, n, icon]) => (
        <Row key={to} to={to} title={n} icon={icon} />
      ))}
    </div>
  );
}
function ProfileCard({ u, own = false }) {
  const symbol = { star: "★", heart: "♥", clover: "♣" }[u.avatarId];
  return (
    <section className="profilecard">
      <div className="profiletop">
        <span className="avatar big">
          {symbol || <img src="/brand/logo.webp" alt="" />}
        </span>
        <div>
          <h2>{u.nickname}</h2>
          <small>{u.tier}</small>
          {u.introduction && <p>{u.introduction}</p>}
        </div>
        {own && (
          <Link className="button" to="/me/edit">
            프로필 수정
          </Link>
        )}
      </div>
      <div className="profilemetrics">
        {[
          [u.pointBalance, "포인트", own ? "/me/points" : null],
          [u.completedErrandCount, "완료한 심부름", own ? "/me/errands" : null],
          [u.communityPostCount, "게시글", own ? "/me/posts" : null],
        ].map(([n, k, to]) => {
          const val = (
            <>
              <b>{n == null ? "—" : fmt(n)}</b>
              <small>{k}</small>
            </>
          );
          return to ? (
            <Link to={to} key={k}>
              {val}
            </Link>
          ) : (
            <div key={k}>{val}</div>
          );
        })}
      </div>
    </section>
  );
}
export function PageList({ load, render, empty, extra }) {
  const [page, set] = useState(0),
    s = useData(
      (sig) => load({ page, size: 20 }, undefined, sig),
      [page, extra],
    );
  return <PageRows s={s} page={page} set={set} render={render} empty={empty} />;
}
function PageRows({s, page, set, render, empty}) {
  return (
    <Result state={s}>
      {(r) => (
        <div className="panel">
          {r.content.length ? (
            r.content.map((x) => (
              <React.Fragment key={x.id ?? x.actionId ?? x.userId}>
                {render(x, s.reload)}
              </React.Fragment>
            ))
          ) : (
            <Empty>{empty}</Empty>
          )}
          <Pager
            page={page}
            set={set}
            more={r.hasNext ?? page + 1 < r.totalPages}
          />
        </div>
      )}
    </Result>
  );
}
function Simple({ title, back, children }) {
  return (
    <>
      <Title title={title} back={back} />
      <div className="panel editor">{children}</div>
    </>
  );
}
export function Account({ parts: [root, page, id] }) {
  const { user, refreshUser } = useApp();
  if (root === "members") return <PublicProfile id={page} />;
  if (root === "inbox") return <InboxPage />;
  if (root === "notices") return <NoticePage id={page} op={id} />;
  if (root === "settings") {
    if (!page)
      return (
        <>
          <Title title="설정" />
          <div className="settingslayout">
            <ProfileCard u={user} own />
            <div>
              <Menu items={menus.settings} />
            </div>
          </div>
        </>
      );
    if (page === "notifications") return <Preferences />;
    if (page === "withdraw") return <Withdrawal />;
    if (page === "google") return <GoogleLink />;
    if (page === "password")
      return (
        <Simple title="비밀번호 변경" back="/settings">
          <Form
            onSave={async (d) => {
              await Me.changePassword(d);
              signOut();
              go("/login");
            }}
          >
            <Field
              type="password"
              name="currentPassword"
              label="현재 비밀번호"
              autoComplete="current-password"
            />
            <Field
              type="password"
              name="newPassword"
              label="새 비밀번호"
              autoComplete="new-password"
              minLength={8}
            />
          </Form>
        </Simple>
      );
  }
  if (root === "me") {
    if (!page)
      return (
        <>
          <Title title="마이페이지" />
          <div className="profilelayout">
            <ProfileCard u={user} own />
            <Menu items={menus.me.filter(([k]) => k !== "/me/edit")} />
          </div>
        </>
      );
    if (page === "edit")
      return (
        <Simple title="프로필 수정" back="/me">
          <Form
            onSave={async (d) => {
              await Me.updateProfile(d);
              go("/me");
              refreshUser();
            }}
          >
            <Field name="name" label="이름" value={user.name} maxLength={30} />
            <Field
              name="nickname"
              label="닉네임"
              value={user.nickname}
              maxLength={30}
            />
            <Field
              name="avatarId"
              label="프로필 아이콘"
              value={user.avatarId}
              options={[
                ["default", "기본"],
                ["star", "별"],
                ["heart", "하트"],
                ["clover", "클로버"],
              ]}
            />
            <Field
              name="introduction"
              type="textarea"
              label="자기소개"
              optional
              value={user.introduction}
              maxLength={500}
            />
          </Form>
        </Simple>
      );
    if (page === "posts") return <MyPosts />;
    if (page === "errands") return <MyErrands />;
    if (page === "points") return <Points />;
    if (page === "report") return <ReportForm />;
    if (page === "blocks")
      return (
        <>
          <Title title="차단 관리" back="/me" />
          <PageList
            load={Safety.listBlockedUsers}
            render={(x, reload) => (
              <Row title={x.nickname}>
                <Action
                  ask="차단을 해제할까요?"
                  fn={async () => {
                    await Safety.unblockUser(x.userId);
                    reload();
                  }}
                >
                  차단 해제
                </Action>
              </Row>
            )}
          />
        </>
      );
    if (["inquiries", "reports"].includes(page))
      return <Tickets kind={page} id={id} />;
  }
  return (
    <Simple title="페이지를 찾을 수 없어요">
      <Link to="/">홈으로 이동</Link>
    </Simple>
  );
}
function PublicProfile({ id }) {
  const [page, set] = useState(0),
    s = useData(
      (sig) => Me.getPublicProfile(id, { page, size: 20 }, undefined, sig),
      [page, id],
    ),
    { user } = useApp();
  return (
    <>
      <Title title="회원 프로필" />
      <Result state={s}>
        {(u) => (
          <>
            <ProfileCard u={u} />
            {String(user.id) !== String(id) && (
              <div className="actions">
                <Action
                  fn={async () =>
                    go("/chats/" + (await Chat.openDirectChat(id)).id)
                  }
                >
                  1:1 대화
                </Action>
                <Link className="button" to={"/me/report?type=USER&id=" + id}>
                  회원 신고
                </Link>
                <Action
                  ask="이 회원을 차단할까요?"
                  fn={async () => {
                    await Safety.blockUser(id);
                    go("/me/blocks");
                  }}
                >
                  차단
                </Action>
              </div>
            )}
            <Section title="모집 중인 심부름">
              {u.recruitingErrands.content.map((e) => (
                <Row key={e.id} to={"/errands/" + e.id} title={e.title} />
              ))}
              {!u.recruitingErrands.content.length && <Empty />}
              <Pager page={page} set={set} more={u.recruitingErrands.hasNext} />
            </Section>
          </>
        )}
      </Result>
    </>
  );
}
function MyPosts() {
  const s = useData((sig) => Me.getMyPosts(undefined, sig));
  return (
    <>
      <Title title="내 게시글" back="/me" />
      <Result state={s}>
        {(a) =>
          a.length ? (
            <div className="panel">
              {a.map((x) => (
                <PostRow key={x.id} p={x} />
              ))}
            </div>
          ) : (
            <Empty />
          )
        }
      </Result>
    </>
  );
}
function MyErrands() {
  const [tab, set] = useState(0);
  return (
    <>
      <Title title="내 심부름" back="/me" />
      <div className="seg">
        {["요청한 심부름", "활동 내역", "내 신청"].map((n, i) => (
          <button key={n} aria-pressed={tab === i} onClick={() => set(i)}>
            {n}
          </button>
        ))}
      </div>
      <PageList
        key={tab}
        load={
          [E.listMyErrands, E.listMyErrandsHistory, E.listMyErrandApplications][
            tab
          ]
        }
        render={(x) => (
          <Row
            to={"/errands/" + (x.errandId || x.id)}
            title={x.title || x.errandTitle || "심부름 신청"}
            meta={x.message}
            end={x.price == null ? x.status : fmt(x.price) + " P"}
          />
        )}
      />
    </>
  );
}
function PointPreview({ user }) {
  const key = "haazy.point-preview." + BASE_URL + "." + user.id;
  const [amount, setAmount] = useState(
    () => Number(localStorage.getItem(key)) || 0,
  );
  return (
    <Extras title="포인트 충전 체험">
      <p>
        체험 포인트 {fmt(amount)} P · 실제 사용 가능한 잔액과 별도로 보관합니다.
      </p>
      <Form
        label="체험 포인트 추가"
        onSave={(d) => {
          const n = Number(d.amount),
            next = n + amount;
          if (n <= 0 || !Number.isSafeInteger(next))
            throw Error("금액을 확인해주세요.");
          localStorage.setItem(key, String(next));
          setAmount(next);
        }}
      >
        <Field name="amount" type="number" min="1" label="체험 포인트" />
      </Form>
    </Extras>
  );
}
function Points() {
  const { user } = useApp();
  const s = useData((sig) => Me.getMyPointSummary(undefined, sig));
  return (
    <>
      <Title title="내 포인트" back="/me" />
      <Result state={s}>
        {(p) => (
          <div className="stats">
            {[
              ["사용 가능", p.availableBalance],
              ["확정 잔액", p.confirmedBalance],
              ["보관 중", p.reservedPoints],
              ["받을 예정", p.pendingRewardPoints],
            ].map(([k, n]) => (
              <div key={k}>
                <small>{k}</small>
                <strong>{fmt(n)} P</strong>
              </div>
            ))}
          </div>
        )}
      </Result>
      {user.grade === "ADMIN" ? (
        <Link className="button" to="/admin/users">
          회원 포인트 충전
        </Link>
      ) : (
        <PointPreview user={user} />
      )}
      <Section title="거래 내역">
        <PageList
          load={Me.listMyPointTransactions}
          render={(x) => (
            <Row
              title={x.title}
              meta={x.date}
              end={(x.amount > 0 ? "+" : "") + fmt(x.amount) + " P"}
            />
          )}
        />
      </Section>
    </>
  );
}
function ReportForm() {
  const q = new URLSearchParams(location.search),
    key = useRequestKey();
  return (
    <Simple title="신고하기" back="/me/reports">
      <Form
        label="신고 접수"
        onSave={async (d) => {
          await Safety.createReport({
            ...d,
            requestId: key(JSON.stringify(d)),
          });
          go("/me/reports");
        }}
      >
        <Field
          label="대상 유형"
          name="targetType"
          options={Object.entries(Safety.REPORT_TARGETS)}
          value={q.get("type") || "USER"}
        />
        <Field
          label="대상 번호"
          name="targetId"
          pattern="[1-9][0-9]*"
          value={q.get("id") || ""}
        />
        <Field
          name="reason"
          type="textarea"
          label="신고 사유"
          maxLength={1000}
        />
      </Form>
    </Simple>
  );
}
function reportPartyLabel(userId, nickname) {
  if (!userId) return "확인할 수 없음";
  return nickname ? `${nickname} (회원 ID ${userId})` : `회원 ID ${userId}`;
}

function AdminReportParties({ reporterId, targetAuthorId }) {
  const [nicknames, setNicknames] = useState({});
  useEffect(() => {
    const controller = new AbortController();
    for (const userId of new Set([reporterId, targetAuthorId].filter(Boolean))) {
      Me.getPublicProfile(userId, { size: 1 }, undefined, controller.signal)
        .then(({ nickname }) => {
          if (!controller.signal.aborted) {
            setNicknames((current) => ({ ...current, [userId]: nickname }));
          }
        })
        .catch(() => {}); // The report remains available with the saved ID.
    }
    return () => controller.abort();
  }, [reporterId, targetAuthorId]);
  return (
    <dl className="admin-report-identities">
      <dt>신고자</dt>
      <dd>{reportPartyLabel(reporterId, nicknames[reporterId])}</dd>
      <dt>신고 대상</dt>
      <dd>{reportPartyLabel(targetAuthorId, nicknames[targetAuthorId])}</dd>
    </dl>
  );
}

function Tickets({ kind, id, admin = false }) {
  const report = kind === "reports",
    base = (admin ? "/admin/" : "/me/") + kind,
    title = (admin ? "" : "내 ") + (report ? "신고" : "문의"),
    key = useRequestKey(),
    [filter, set] = useState("");
  if (id === "new" && !report && !admin)
    return (
      <Simple title="문의 작성" back={base}>
        <Form
          label="문의 접수"
          onSave={async (d) => {
            await Member.createInquiry({
              ...d,
              requestId: key(JSON.stringify(d)),
            });
            go(base);
          }}
        >
          <Field name="title" label="제목" maxLength={100} />
          <Field
            name="content"
            label="문의 내용"
            type="textarea"
            maxLength={5000}
          />
        </Form>
      </Simple>
    );
  if (id) return <TicketDetail {...{ report, admin, id, base }} />;
  const fetcher = admin
    ? report
      ? Support.listAdminReports
      : Support.listAdminInquiries
    : report
      ? Safety.listMyReports
      : Member.listMyInquiries;
  return (
    <>
      <Title
        title={title}
        back={admin ? "/admin" : "/me"}
        action={
          !admin && (
            <Link
              className="primary"
              to={report ? "/me/report" : base + "/new"}
            >
              {report ? "신고하기" : "문의 작성"}
            </Link>
          )
        }
      />
      {report && admin && (
        <select
          aria-label="처리 상태"
          value={filter}
          onChange={(e) => set(e.target.value)}
        >
          <option value="">전체</option>
          {Object.entries(Safety.REPORT_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      )}
      <PageList
        key={filter}
        load={(o, t, s) => fetcher({ ...o, status: filter || undefined }, t, s)}
        render={(x) => (
          <Row
            to={base + "/" + x.id}
            title={x.title || x.reason}
            meta={
              report && admin ? (
                <span className="admin-report-identities">
                  <span>신고자: {reportPartyLabel(x.reporterId)}</span>
                  <span>신고 대상: {reportPartyLabel(x.targetAuthorId)}</span>
                  <span>{date(x.createdAt)}</span>
                </span>
              ) : (
                date(x.createdAt)
              )
            }
            end={
              (report ? Safety.REPORT_LABELS : Member.INQUIRY_LABELS)[x.status]
            }
          />
        )}
      />
    </>
  );
}
function TicketDetail({ id, report, admin, base }) {
  const s = useData((sig) =>
    (admin
      ? report
        ? Support.getAdminReport
        : Support.getAdminInquiry
      : report
        ? Safety.getMyReport
        : Member.getMyInquiry)(
      admin || !report ? Number(id) : id,
      undefined,
      sig,
    ),
  );
  return (
    <Simple title={report ? "신고 상세" : "문의 상세"} back={base}>
      <Result state={s}>
        {(x) => (
          <>
            <span className="tag">
              {
                (report ? Safety.REPORT_LABELS : Member.INQUIRY_LABELS)[
                  x.status
                ]
              }
            </span>
            <h2>{x.title || Safety.REPORT_TARGETS[x.targetType]}</h2>
            {admin && report && (
              <AdminReportParties
                key={x.id}
                reporterId={x.reporterId}
                targetAuthorId={x.targetAuthorId}
              />
            )}
            <p className="prose">{x.content || x.reason}</p>
            {x.answer && <p>답변 · {x.answer}</p>}
            {admin && x.target && (
              <p>
                {x.target.available
                  ? x.target.title || x.target.text
                  : "확인할 수 없는 대상"}
              </p>
            )}
            {admin && (
              <Form
                label="처리 결과 저장"
                onSave={async (d) => {
                  await (
                    report ? Support.processReport : Support.processInquiry
                  )(Number(id), d);
                  s.reload();
                }}
              >
                <Field
                  label="처리 상태"
                  name="status"
                  options={Object.entries(
                    report
                      ? { RESOLVED: "해결", DISMISSED: "기각" }
                      : Member.INQUIRY_LABELS,
                  )}
                />
                <Field
                  label={report ? "처리 메모" : "답변"}
                  name={report ? "resolutionNote" : "answer"}
                  type="textarea"
                  value={report ? x.resolutionNote : x.answer}
                />
              </Form>
            )}
          </>
        )}
      </Result>
    </Simple>
  );
}
function Preferences() {
  const s = useData((sig) =>
      Settings.getNotificationPreferences(undefined, sig),
    ),
    devices = useData((sig) => Settings.listPushDevices(undefined, sig));
  const labels = {
    pushEnabled: "전체 푸시",
    chatEnabled: "채팅 알림",
    errandEnabled: "심부름 알림",
    noticeEnabled: "공지 알림",
  };
  return (
    <Simple title="알림 설정" back="/settings">
      <Result state={s}>
        {(p) => (
          <Form
            onSave={async (d) => {
              await Settings.updateNotificationPreferences(
                Object.fromEntries(
                  Object.keys(labels)
                    .filter((k) => k in p)
                    .map((k) => [k, d[k] === "on"]),
                ),
              );
              s.reload();
            }}
          >
            {Object.keys(labels)
              .filter((k) => k in p)
              .map((k) => (
                <label className="check" key={k}>
                  <input type="checkbox" name={k} defaultChecked={p[k]} />
                  {labels[k]}
                </label>
              ))}
          </Form>
        )}
      </Result>
      <Section title="등록된 기기">
        <Result state={devices}>
          {(items) =>
            items.length ? (
              items.map((x) => (
                <div key={x.installationId}>
                  <b>{x.platform}</b>
                  <Form
                    label="기기 설정 저장"
                    onSave={async (d) => {
                      await Settings.updatePushDevice(
                        x.installationId,
                        Object.fromEntries(
                          ["enabled", "chatEnabled", "errandEnabled"].map(
                            (k) => [k, d[k] === "on"],
                          ),
                        ),
                      );
                      devices.reload();
                    }}
                  >
                    {["enabled", "chatEnabled", "errandEnabled"].map((k) => (
                      <label className="check" key={k}>
                        <input type="checkbox" name={k} defaultChecked={x[k]} />
                        {labels[k] || "이 기기에서 받기"}
                      </label>
                    ))}
                  </Form>
                  <Action
                    ask="이 기기 등록을 해제할까요?"
                    fn={async () => {
                      await Settings.deletePushDevice(x.installationId);
                      devices.reload();
                    }}
                  >
                    등록 해제
                  </Action>
                </div>
              ))
            ) : (
              <Empty>등록된 모바일 기기가 없어요.</Empty>
            )
          }
        </Result>
        <p>
          이 브라우저에서는 알림함으로 확인할 수 있어요. 서버의 기기 푸시는
          Android와 iOS를 지원합니다.
        </p>
      </Section>
    </Simple>
  );
}
function GoogleLink() {
  const [pwd, set] = useState(""),
    { announce } = useApp();
  return (
    <Simple title="Google 계정 연결" back="/settings">
      <label className="field">
        현재 비밀번호
        <input
          type="password"
          autoComplete="current-password"
          value={pwd}
          onChange={(e) => set(e.target.value)}
        />
      </label>
      {pwd && (
        <Google
          onCredential={async (t, s) => {
            await Auth.linkGoogleAccount(
              { currentPassword: pwd, googleIdToken: t },
              undefined,
              s,
            );
            if (s.aborted) return;
            set("");
            announce("Google 계정을 연결했어요.");
          }}
        />
      )}
    </Simple>
  );
}
function Withdrawal() {
  const s = useData((sig) => Leave.previewWithdrawal(undefined, sig));
  return (
    <Simple title="회원 탈퇴" back="/settings">
      <Result state={s}>
        {(v) => (
          <>
            <p>탈퇴 시 소멸할 포인트 · {fmt(v.pointBalance)} P</p>
            {v.blockers.length ? (
              v.blockers.map((b) => (
                <p key={b}>{Leave.WITHDRAWAL_BLOCKERS[b] || b}</p>
              ))
            ) : (
              <Form
                danger
                label="회원 탈퇴"
                onSave={async (d) => {
                  if (!confirm("회원 탈퇴를 최종 확인할까요?")) return;
                  await Leave.confirmWithdrawal({
                    consent: d.consent === "on",
                    confirmationToken: v.confirmationToken,
                  });
                  signOut();
                  go("/login");
                }}
              >
                <label className="check">
                  <input name="consent" type="checkbox" required />
                  잔여 포인트 소멸 및 회원 탈퇴에 동의합니다.
                </label>
              </Form>
            )}
          </>
        )}
      </Result>
    </Simple>
  );
}
export function GuidesPage({ member = false }) {
  const s = useData(async (sig) => ({
    ...(await Guides.getPublicGuides(sig)),
    ...(member ? await Guides.getMemberGuides(undefined, sig) : {}),
  }));
  return (
    <Simple title="이용 안내" back={member ? "/me" : "/login"}>
      <Result state={s}>
        {(r) =>
          Object.entries(r).map(([k, x]) => (
            <div className="row" key={k}>
              <b>
                {
                  {
                    terms: "이용약관",
                    privacy: "개인정보처리방침",
                    notices: "공지 안내",
                  }[k]
                }
              </b>
              {x.status === "CONFIGURED" ? (
                <a href={x.url} target="_blank" rel="noreferrer">
                  문서 열기 ↗
                </a>
              ) : (
                <span>문서 준비 중</span>
              )}
            </div>
          ))
        }
      </Result>
    </Simple>
  );
}
function NoticeList({render}) {
  const [{page}, update] = useBoardView({page:0});
  const s = useListData("notices", ["board", page, 20], signal => Notices.listNotices({page, size:20}, undefined, signal));
  return <PageRows s={s} page={page} set={page => update({page})} render={render} />;
}
function NoticePage({ id, op }) {
  const { user } = useApp(),
    admin = user.grade === "ADMIN";
  if (!id)
    return (
      <>
        <Title
          title="공지사항"
          action={
            admin && (
              <Link className="primary" to="/notices/new">
                공지 작성
              </Link>
            )
          }
        />
        <NoticeList
          render={(n) => (
            <Row
              to={"/notices/" + n.id}
              title={n.title}
              meta={date(n.createdAt)}
              icon={Megaphone}
            />
          )}
        />
      </>
    );
  return (
    <NoticeDetail
      id={id}
      edit={admin && (id === "new" || op === "edit")}
      admin={admin}
    />
  );
}
function NoticeDetail({ id, edit, admin }) {
  const s = useData((sig) =>
    id === "new" ? {} : Notices.getNotice(id, undefined, sig),
  );
  return (
    <Simple title={edit ? "공지 작성·수정" : "공지사항"} back="/notices">
      <Result state={s}>
        {(n) =>
          edit ? (
            <Form
              onSave={async (d) =>
                go(
                  "/notices/" +
                    (
                      await (id === "new"
                        ? Notices.createNotice(d)
                        : Notices.updateNotice(id, d))
                    ).id,
                )
              }
            >
              <Field
                name="title"
                label="제목"
                value={n.title}
                maxLength={100}
              />
              <Field
                name="content"
                label="본문"
                type="textarea"
                value={n.content}
                maxLength={5000}
              />
            </Form>
          ) : (
            <>
              <h2>{n.title}</h2>
              <small>{date(n.createdAt)}</small>
              <p className="prose">{n.content}</p>
              {admin && (
                <div className="actions">
                  <Link className="button" to={"/notices/" + id + "/edit"}>
                    수정
                  </Link>
                  <Action
                    ask="공지를 삭제할까요?"
                    fn={async () => {
                      await Notices.deleteNotice(id);
                      go("/notices");
                    }}
                  >
                    삭제
                  </Action>
                </div>
              )}
            </>
          )
        }
      </Result>
    </Simple>
  );
}
function InboxPage() {
  const { refreshInbox } = useApp();
  return (
    <>
      <Title title="알림함" />
      <PageList
        load={Inbox.listNotifications}
        render={(x, reload) => (
          <InboxRow
            x={x}
            reload={() => {
              reload();
              refreshInbox();
            }}
          />
        )}
      />
    </>
  );
}
function InboxRow({ x, reload }) {
  const [show, set] = useState(false);
  const task = useTask();
  const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const invite = x.type === "CHAT_INVITATION";
  return (
    <div className="inboxrow">
      <span className="action"><button type="button" aria-busy={task.busy} onClick={() => task.run(async () => {
          if (invite && x.invitationStatus === "PENDING") {
            set(true);
            if (!x.readAt) await Inbox.markNotificationRead(x);
            return;
          }
          if (!x.readAt) await Inbox.markNotificationRead(x);
          if (!live.current) return;
          const url =
            x.type === "NOTICE"
              ? "/notices/"
              : x.type === "CHAT_MESSAGE" ||
                  (invite && x.invitationStatus === "ACCEPTED")
                ? "/chats/"
                : x.type.startsWith("ERRAND_")
                  ? "/errands/"
                  : null;
          if (url) go(url + x.targetId);
          else reload();
        })}>
        <Bell size={18} />
        <span>
          <b>
            {x.title ||
              {
                CHAT_INVITATION: "채팅방 초대",
                CHAT_MESSAGE: "새 메시지",
                NOTICE: "공지사항",
              }[x.type] ||
              "심부름 알림"}
          </b>
          <small>
            {invite ? "채팅 초대 · " : ""}
            {date(x.createdAt)} · {x.readAt ? "읽음" : "읽지 않음"}
          </small>
        </span>
      </button><Feedback task={task} /></span>
      {show && <Invitation item={x} after={reload} close={() => set(false)} />}
    </div>
  );
}
function Invitation({ item: x, after, close }) {
  const dialog = useRef(null);
  const active = useRef(true);
  const decision = useTask();
  const s = useData((sig) => Chat.getChatInvitation(x.id, undefined, sig), [x.id]);
  useEffect(() => {
    const el = dialog.current;
    const opener = el.closest(".inboxrow")?.querySelector("button");
    active.current = true;
    el.showModal();
    return () => {
      active.current = false;
      el.close();
      opener?.focus({preventScroll:true});
    };
  }, []);
  async function decide(status) {
    const r = await Chat.decideChatInvitation(x.id, status);
    if (!active.current) return;
    if (r.roomId !== x.targetId) throw Error("초대 대상을 확인해주세요.");
    if (status === "ACCEPTED") go("/chats/" + r.roomId);
    else { close(); after(); }
  }
  return (
    <dialog ref={dialog} className="invite-dialog" aria-label="채팅 초대" onCancel={(event) => { event.preventDefault(); close(); }}>
      <header><h2>채팅 초대</h2><button type="button" onClick={close}>닫기</button></header>
      <Result state={s}>{(v) => <div>
        <strong>{v.roomName}</strong>
        <p>{v.members.map((m) => m.nickname).join(", ")}</p>
        <div className="actions">
          <button disabled={decision.busy} className="primary" onClick={() => decision.run(() => decide("ACCEPTED"))}>초대 수락</button>
          <button disabled={decision.busy} onClick={() => decision.run(() => decide("DECLINED"))}>초대 거절</button>
        </div>
        <Feedback task={decision} />
      </div>}</Result>
    </dialog>
  );
}
export function AdminPages({ parts: [_, kind, id] }) {
  if (!kind)
    return (
      <>
        <Title title="운영 관리" />
        <Menu items={menus.admin} />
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
    { announce } = useApp(),
    key = useRequestKey();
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
