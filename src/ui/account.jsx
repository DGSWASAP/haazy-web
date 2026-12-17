import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useMemberProfile } from "./authorProfile";
import { getErrandStatusLabel, getErrandStatusOptions } from "../constants/errands";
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
  RefreshCw,
  Megaphone,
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
  Support,
} from "../data";
import {
  Avatar,
  Title,
  Section,
  Link,
  Row,
  useData,
  useListData,
  useBoardPaging,
  useBoardView,
  Result,
  Empty,
  Pager,
  Field,
  Form,
  Action,
  RecordActions,
  go,
  usePageNavigation,
  useApp,
  Extras,
  useRequestKey,
  useRequestScope,
  useTask,
  Feedback,
  fmt,
  date,
} from "./common";
import { BASE_URL } from "../constants/api";
import { listMyModeration } from "../services/api/community/moderationApi";
import { memberLabel } from "../services/chatLabels";
import { completedPages, postTotal } from "../services/myActivity";
import { isTemporaryReadError } from "../services/listCache";
import { Google } from "./auth";
import { PostRow } from "./home";
import { getSessionRevision, signOut } from "../services/session";
const menus = {
  me: [
    ["/me/edit", "프로필 수정", IdCard],
    ["/me/points", "내 포인트", Coins],
    ["/me/posts", "내 게시글", BookOpen],
    ["/me/errands", "내 심부름", HandHelping],
    ["/me/inquiries", "내 문의", MessageSquare],
    ["/me/reports", "내 신고", Flag],
    ["/me/post-moderation", "게시글 조치 내역", ShieldCheck],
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
};
function ProfileRefresh({ stats }) {
  const { profileRefresh } = useApp();
  const busy = profileRefresh.busy || stats.busy;
  function reload() {
    if (busy) return;
    profileRefresh.reload();
    stats.reload();
  }
  return (
    <button type="button" aria-disabled={busy} aria-busy={busy} aria-label="내 정보 새로고침" onClick={reload}>
      {busy ? "확인 중…" : "새로고침"}
    </button>
  );
}
function Menu({ items }) {
  return (
    <div className="menucards">
      {items.map(([to, n, icon]) => (
        <Row key={to} to={to} title={n} icon={icon} />
      ))}
    </div>
  );
}
function OwnProfile({ settings = false }) {
  const { user } = useApp();
  const summary = useData((signal) => Me.getMyProfileStats(undefined, signal), [user.id]);
  const requested = useData((signal) => Me.getMyRequestedCount(user.id, signal), [user.id]);
  const stats = {
    busy: summary.busy || requested.busy,
    data: summary.data && {
      ...summary.data,
      postCount: postTotal(summary.data.communityPostCount, requested.data),
    },
    reload() {
      summary.reload();
      requested.reload();
    },
  };
  return (
    <>
      <Title title={settings ? "설정" : "마이페이지"} action={!settings && <ProfileRefresh stats={stats} />} />
      <div className={settings ? "settingslayout" : "profilelayout"}>
        <ProfileCard u={user} stats={stats} />
        {settings ? (
          <div><Menu items={menus.settings} /></div>
        ) : (
          <Menu items={menus.me.filter(([k]) => k !== "/me/edit")} />
        )}
      </div>
    </>
  );
}
function ProfileCard({ u, stats }) {
  const own = !!stats;
  const metrics = own ? stats.data : u;
  const unavailable = own && !stats.busy && (!metrics || Object.values(metrics).includes(null));
  return (
    <section className="profilecard">
      <div className="profiletop">
        <Avatar id={u.avatarId} large />
        <div>
          <h2>{u.nickname}</h2>
          <small>{u.tier}</small>
        </div>
        {u.introduction && <p>{u.introduction}</p>}
        {own && (
          <Link className="button" to="/me/edit">
            프로필 수정
          </Link>
        )}
      </div>
      <div className="profilemetrics" aria-busy={stats?.busy} aria-live={own ? "polite" : undefined}>
        {[
          [metrics?.pointBalance, "포인트", own ? "/me/points" : null],
          [metrics?.completedErrandCount, "완료한 심부름", own ? "/me/errands/completed" : null],
          [own ? metrics?.postCount : metrics.communityPostCount, "게시글", own ? "/me/posts" : null],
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
      {unavailable && (
        <div className="actions" role="status">
          <small>표시되지 않은 통계가 있어요.</small>
          <button type="button" onClick={stats.reload}>통계 다시 시도</button>
        </div>
      )}
    </section>
  );
}
export function PageList({ load, render, empty, extra, keepOnReload = false }) {
  const [{ page }, update] = useBoardView({ page: 0 }),
    s = useData(
      (sig) => load({ page, size: 20 }, undefined, sig),
      [page, extra],
      { keepOnReload },
    );
  return <PageRows s={s} page={page} set={(page) => update({ page })} render={render} empty={empty} />;
}
function PageRows({ s, page, set, render, empty }) {
  const loading = (s.data?.page ?? s.data?.number) !== page;
  const [listRef, turn] = useBoardPaging(page, loading, ({ page }) => set(page));
  const restore = useRef(null);
  function reload({ focusRow } = {}) {
    restore.current = focusRow;
    s.reload();
  }
  useLayoutEffect(() => {
    if (restore.current == null || s.busy) return;
    const index = restore.current;
    restore.current = null;
    if (!listRef.current || document.activeElement !== document.body) return;
    const rows = listRef.current.querySelectorAll(":scope > [data-page-item]");
    rows[Math.min(index, rows.length - 1)]?.focus();
  }, [s.busy, s.data, listRef]);
  // Resolving a case or unblocking a member can remove the last page.
  const lastPage = !loading && page > 0 && !s.data.content.length && page >= s.data.totalPages
    ? Math.max(0, s.data.totalPages - 1)
    : null;
  useEffect(() => {
    if (lastPage === null) return;
    if (document.activeElement === document.body) turn(lastPage);
    else set(lastPage);
  }, [lastPage, turn, set]);
  return (
    <Result state={lastPage === null ? s : { busy: true }}>
      {(r) => (
        <div className="panel" ref={listRef}>
          {r.content.length ? (
            r.content.map((x) => (
              <React.Fragment key={x.source ? x.source + "/" + x.id : x.id ?? x.actionId ?? x.userId}>
                {render(x, reload, r.content)}
              </React.Fragment>
            ))
          ) : (
            <Empty>{empty}</Empty>
          )}
          <Pager
            page={page}
            set={turn}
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
// A lost response can mean the write succeeded. Include those fields on the
// next explicit save, even if the user has changed them back to the old values.
function useSaveChanges(values, save) {
  const uncertain = useRef(new Set());
  return async (fields) => {
    const changes = Object.fromEntries(
      Object.entries(fields).filter(([key, value]) =>
        uncertain.current.has(key) || value !== (values[key] ?? "")),
    );
    if (!Object.keys(changes).length) return false;
    try {
      await save(changes);
      uncertain.current.clear();
      return true;
    } catch (error) {
      if (isTemporaryReadError(error) || error.code === "UNCONFIRMED_PATCH")
        for (const key of Object.keys(changes)) uncertain.current.add(key);
      throw error;
    }
  };
}
function ProfileField({ name, ...props }) {
  const { user } = useApp();
  const [edit, setEdit] = useState(null);
  const saved = user[name] ?? "";
  return (
    <Field {...props} name={name} controlled value={edit ?? saved}
      onChange={(e) => setEdit(e.target.value === saved ? null : e.target.value)} />
  );
}
export function Account({ parts: [root, page, id] }) {
  const { user, saveProfile } = useApp();
  // Leave the write code in this lazy screen. The shell guards saves
  // across route changes, including a second visit to this editor.
  const saveChanges = useSaveChanges(user, changes => saveProfile(() => Me.updateProfile(changes)));
  const navigate = usePageNavigation();
  if (root === "members") return <PublicProfile id={page} />;
  if (root === "inbox") return <InboxPage />;
  if (root === "notices") return <NoticePage id={page} op={id} />;
  if (root === "settings") {
    if (!page) return <OwnProfile settings />;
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
    if (!page) return <OwnProfile />;
    if (page === "edit")
      return (
        <Simple title="프로필 수정" back="/me">
          <Form
            onSave={async (d) => {
              await saveChanges(d);
              navigate("/me");
            }}
          >
            <ProfileField name="name" label="이름" maxLength={30} />
            <ProfileField
              name="nickname"
              label="닉네임"
              maxLength={30}
            />
            <ProfileField
              name="avatarId"
              label="프로필 아이콘"
              options={[
                ["default", "기본"],
                ["star", "별"],
                ["heart", "하트"],
                ["clover", "클로버"],
              ]}
            />
            <ProfileField
              name="introduction"
              type="textarea"
              label="자기소개"
              optional
              maxLength={500}
            />
          </Form>
        </Simple>
      );
    if (page === "posts") return <MyPosts />;
    if (page === "errands" && id === "completed") return <CompletedErrands />;
    if (page === "errands") return <MyErrands />;
    if (page === "points") return <Points />;
    if (page === "report") return <ReportForm />;
    if (page === "post-moderation" && !id)
      return (
        <>
          <Title title="내 게시글 조치 내역" back="/me" sub="표시 시각은 한국 시간 기준입니다." />
          <PageList
            load={listMyModeration}
            empty="게시글 조치 내역이 없습니다."
            render={(notice) => <ModerationNotice notice={notice} />}
          />
          <p><Link className="button" to="/me/inquiries">조치에 대해 문의하기</Link></p>
        </>
      );
    if (page === "blocks")
      return (
        <>
          <Title title="차단 관리" back="/me" />
          <PageList
            load={Safety.listBlockedUsers}
            render={(x, reload, rows) => {
              const name = x.nickname.trim();
              const duplicate = rows.some((other) => other !== x && other.nickname.trim() === name);
              const label = !name ? `회원 번호 ${x.userId}` : duplicate ? `${name} · 회원 번호 ${x.userId}` : name;
              return (
                <div className="row candidate" data-page-item tabIndex={-1}>
                  <strong id={"blocked-" + x.userId}>{label}</strong>
                  <Action
                    revealError
                    aria-describedby={"blocked-" + x.userId}
                    ask={`${label} 님의 차단을 해제할까요?`}
                    fn={async () => {
                      await Safety.unblockUser(x.userId);
                      reload({ focusRow: rows.indexOf(x) });
                    }}
                  >
                    차단 해제
                  </Action>
                </div>
              );
            }}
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
const noticeTime = new Intl.DateTimeFormat("ko-KR", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul",
});

function ModerationNotice({ notice }) {
  const heading = "moderation-" + notice.id;
  return (
    <article className="moderation-notice" data-page-item tabIndex={-1} aria-labelledby={heading}>
      <h2 id={heading}>
        게시글 #{notice.postId}
        <span data-restored={!!notice.restoredAt}>{notice.restoredAt ? "복구됨" : "숨김 조치"}</span>
      </h2>
      <p><strong>적용 기준</strong> {notice.rule}</p>
      <p><strong>숨김 사유</strong> {notice.reason}</p>
      <small>조치 시각 <time dateTime={notice.createdAt}>{noticeTime.format(new Date(notice.createdAt))}</time></small>
      {notice.restoredAt && (
        <>
          <p><strong>복구 사유</strong> {notice.restoreReason}</p>
          <small>복구 시각 <time dateTime={notice.restoredAt}>{noticeTime.format(new Date(notice.restoredAt))}</time></small>
        </>
      )}
    </article>
  );
}

function PublicProfile({ id }) {
  const navigate = usePageNavigation();
  const [{ page }, update] = useBoardView({ page: 0 }),
    s = useMemberProfile(id, page),
    { user } = useApp();
  const [list, turn] = useBoardPaging(page, s.data?.recruitingErrands.page !== page, update);
  return (
    <>
      <Title title="회원 프로필" back={history.state?.fromDetail} />
      <Result state={s}>
        {(u) => (
          <>
            <ProfileCard u={u} />
            {String(user.id) !== String(id) && (
              <div className="actions">
                <Action
                  fn={async () =>
                    navigate("/chats/" + (await Chat.openDirectChat(id)).id)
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
                    navigate("/me/blocks");
                  }}
                >
                  차단
                </Action>
              </div>
            )}
            <Section title="모집 중인 심부름">
              <div ref={list}>
                {u.recruitingErrands.content.map((e) => (
                  <Row key={e.id} to={"/errands/" + e.id} title={e.title} end={fmt(e.price) + " P"} />
                ))}
              </div>
              {!u.recruitingErrands.content.length && (
                <Empty>{page ? "이 페이지에 모집 중인 심부름이 없어요." : "모집 중인 심부름이 없어요."}</Empty>
              )}
              <Pager page={page} set={turn} more={u.recruitingErrands.hasNext} />
            </Section>
          </>
        )}
      </Result>
    </>
  );
}
function MyPosts() {
  const [{ requested }, update] = useBoardView({ requested: false }, "postType");
  return (
    <>
      <Title title="내 게시글" back="/me" />
      <div className="seg" role="group" aria-label="게시글 종류">
        <button aria-pressed={!requested} onClick={() => update({ requested: false })}>커뮤니티 글</button>
        <button aria-pressed={requested} onClick={() => update({ requested: true })}>요청한 심부름</button>
      </div>
      {requested ? (
        <PageList load={E.listMyErrands} render={errandRow} empty="요청한 심부름이 없어요." />
      ) : <MyCommunityPosts />}
    </>
  );
}
function MyCommunityPosts() {
  const { user } = useApp();
  const s = useData((sig) => Me.getMyPosts(undefined, sig, user.id, user.communityPostCount), [user.id, user.communityPostCount]);
  return <Result state={s}>{posts => <MyPostList posts={posts} />}</Result>;
}
function MyPostList({ posts }) {
  // A null category is a filterable group of posts without a public label.
  const [{ category }, update] = useBoardView({}, "postCategory");
  const categories = [...new Set(posts.map((p) => p.category))];
  const selected = categories.includes(category) ? category : undefined;
  const defaultLabel = categories.includes("기본 분류") ? "기본 분류 (이름 없음)" : "기본 분류";
  // Only a successful load can retire a category from this history entry.
  useLayoutEffect(() => {
    if (category !== selected) update({ category: undefined });
  }, [category, selected, update]);
  if (!posts.length) return <Empty />;
  const visible = selected === undefined ? posts : posts.filter((p) => p.category === selected);
  return (
    <>
      {categories.length > 1 && (
        <div className="seg post-categories" role="group" aria-label="내 게시글 카테고리">
          <button aria-pressed={selected === undefined} onClick={() => update({ category: undefined })}>전체</button>
          {categories.map((name) => (
            <button key={name ?? ""} aria-pressed={name === selected} onClick={() => update({ category: name })}>
              {name === "전체" ? "전체 (카테고리)" : name ?? defaultLabel}
            </button>
          ))}
        </div>
      )}
      <div className="panel">
        <h2 className="sr" aria-live="polite" aria-atomic="true">작성한 게시글 {visible.length}개</h2>
        {visible.map((x) => (
          <PostRow key={x.id} p={x} />
        ))}
      </div>
    </>
  );
}
function errandRow(item) {
  return (
    <Row to={"/errands/" + item.id} title={item.title}
      meta={getErrandStatusLabel(item.status)} end={fmt(item.price) + " P"} />
  );
}
function CompletedErrands() {
  const { user } = useApp();
  const [load] = useState(() => completedPages(user.id, E.listMyErrandsHistory));
  return (
    <>
      <Title title="완료한 심부름" back="/me" sub="내가 수행해 완료한 심부름만 표시해요." />
      <PageList load={load} render={errandRow} empty="수행을 완료한 심부름이 없어요." />
    </>
  );
}
function MyErrands() {
  const [{ tab, page, status }, update] = useBoardView({ tab: 0, page: 0, status: "" });
  const load = [E.listMyErrands, E.listMyErrandsHistory, E.listMyErrandApplications][tab];
  const s = useData((signal) => load({ page, size: 20 }, undefined, signal), [tab, page]);
  const statusOf = (item) => tab === 2 ? item.status : item.workflowStatus || item.status;
  // These endpoints paginate before filtering. Keep their page count even
  // when the selected status has no matches on the current page.
  const filtered = s.data && status
    ? { ...s, data: { ...s.data, content: s.data.content.filter((x) => statusOf(x) === status) } }
    : s;
  return (
    <>
      <Title title="내 심부름" back="/me" />
      <div className="seg">
        {["요청한 심부름", "활동 내역", "내 신청"].map((n, i) => (
          <button key={n} aria-pressed={tab === i} onClick={() => {
            if (tab !== i) update({ tab: i, page: 0, status: "" });
          }}>
            {n}
          </button>
        ))}
      </div>
      <div className="tools">
        <label className="field">
          현재 페이지 상태
          <select value={status} onChange={(event) => update({ status: event.target.value })}>
            <option value="">전체</option>
            {getErrandStatusOptions(tab === 2).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        {filtered.data && <small role="status">{filtered.data.content.length}건</small>}
      </div>
      <PageRows
        s={filtered}
        page={page}
        set={(page) => update({ page })}
        empty={status ? <span data-page-item tabIndex={-1}>현재 페이지에 이 상태의 내역이 없어요.</span> : undefined}
        render={(x) => (
          <Row
            to={"/errands/" + (x.errandId || x.id)}
            title={x.title || x.errandTitle || "심부름 신청"}
            meta={x.price == null ? x.message : [getErrandStatusLabel(statusOf(x)), x.message].filter(Boolean).join(" · ")}
            end={x.price == null ? getErrandStatusLabel(statusOf(x)) : fmt(x.price) + " P"}
          />
        )}
      />
    </>
  );
}
function PointPreview({ user }) {
  const key = "haazy.point-preview." + BASE_URL + "." + user.id;
  const writes = useRequestScope();
  function read() {
    try {
      return Number(localStorage.getItem(key)) || 0;
    } catch {
      throw Error("이 브라우저에서 체험 포인트를 불러올 수 없어요.");
    }
  }
  const stored = useData(read, [key], { keepOnReload: true });
  useEffect(() => {
    const changed = (event) => {
      if (event.key === key || event.key === null) stored.reload();
    };
    window.addEventListener("storage", changed);
    return () => window.removeEventListener("storage", changed);
  }, [key, stored.reload]);
  function add({ amount }) {
    const n = Number(amount);
    function commit() {
      // Another tab may have changed the total since this form was rendered.
      const next = read() + n;
      if (n <= 0 || !Number.isSafeInteger(next)) throw Error("금액을 확인해주세요.");
      try {
        localStorage.setItem(key, String(next));
      } catch {
        throw Error("체험 포인트를 저장하지 못했어요. 브라우저 저장 공간을 확인해주세요.");
      }
      stored.reload();
    }
    return navigator.locks ? navigator.locks.request(key, { signal: writes.start() }, commit) : commit();
  }
  return (
    <Extras title="포인트 충전 체험">
      <Result state={stored}>{amount => <>
        <p>체험 포인트 {fmt(amount)} P · 실제 사용 가능한 잔액과 별도로 보관합니다.</p>
        <Form label="체험 포인트 추가" onSave={add}>
          <PreviewAmount />
        </Form>
      </>}</Result>
    </Extras>
  );
}
function PreviewAmount() {
  const [input, setInput] = useState({ value: "" });
  const [badInput, setBadInput] = useState(false);
  const current = Number(input.value);
  const invalid = badInput || current < 0 || !Number.isSafeInteger(current);
  return (
    <>
      <Field name="amount" type="number" min="1" label="체험 포인트"
        controlled value={input.value} onChange={(e) => setInput({ value: e.target.value })}
        onInput={(e) => setBadInput(e.currentTarget.validity.badInput)} />
      <div className="seg" role="group" aria-label="체험 금액 빠른 입력">
        {[1000, 5000, 10000].map((step) => (
          <button key={step} type="button"
            disabled={invalid || !Number.isSafeInteger(current + step)}
            onClick={() => setInput({ value: String(current + step), preset: true })}>
            +{fmt(step)}
          </button>
        ))}
      </div>
      <span className="sr" role="status">{input.preset && "입력 금액 " + fmt(current) + " P"}</span>
    </>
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
      <PointTransactions />
    </>
  );
}
function PointTransactions() {
  const [{ page, type }, update] = useBoardView({ page: 0, type: "all" });
  const s = useData((signal) => Me.listMyPointTransactions({ page, size: 20 }, undefined, signal), [page]);
  const filtered = s.data && type !== "all"
    ? { ...s, data: { ...s.data, content: s.data.content.filter((x) => x.type === type) } }
    : s;
  return (
    <Section title="거래 내역">
      <div className="seg" role="group" aria-label="현재 페이지 거래 유형">
        {[["all", "전체"], ["earn", "적립 (+)"], ["spend", "사용 (-)"]].map(([value, label]) => (
          <button key={value} aria-pressed={type === value} onClick={() => update({ type: value })}>
            {label}
          </button>
        ))}
      </div>
      <p role="status">현재 페이지 기준{filtered.data && " · " + filtered.data.content.length + "건"}</p>
      <PageRows
        s={filtered}
        page={page}
        set={(page) => update({ page })}
        empty={type !== "all"
          ? <span data-page-item tabIndex={-1}>현재 페이지에 이 유형의 거래가 없어요.</span>
          : "거래 내역이 없습니다."}
        render={(x) => (
          <Row
            pageItem
            title={x.title}
            meta={x.date}
            end={(x.amount > 0 ? "+" : "") + fmt(x.amount) + " P"}
          />
        )}
      />
    </Section>
  );
}

function ReportForm() {
  const navigate = usePageNavigation();
  const q = new URLSearchParams(location.search),
    key = useRequestKey();
  const chatTarget = q.get("type") === "CHAT_MESSAGE" && /^[1-9][0-9]*$/.test(q.get("id")) &&
    /^\/chats\/\d+$/.test(history.state?.fromDetail) ? q.get("id") : null;
  return (
    <Simple title="신고하기" back={history.state?.fromDetail || "/me/reports"}>
      <Form
        label="신고 접수"
        onSave={async (d) => {
          const targetType = chatTarget ? "CHAT_MESSAGE" : d.targetType;
          const targetId = chatTarget || d.targetId;
          await Safety.createReport({
            targetType, targetId, reason: d.reason,
            requestId: key.get(JSON.stringify([targetType, targetId, d.reason.trim()])),
          });
          navigate("/me/reports");
        }}
      >
        <Field
          label="대상 유형"
          name="targetType"
          options={Object.entries(Safety.REPORT_TARGETS)}
          disabled={!!chatTarget}
          value={q.get("type") || "USER"}
        />
        <Field
          label="대상 번호"
          name="targetId"
          pattern="[1-9][0-9]*"
          readOnly={!!chatTarget}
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

function AdminReportParties({ item }) {
  const { reporterId, targetAuthorId, reporterNickname, targetAuthorNickname } = item;
  const loadReporter = reporterNickname === undefined && reporterId;
  const loadTarget = targetAuthorNickname === undefined && targetAuthorId;
  const [nicknames, setNicknames] = useState({});
  useEffect(() => {
    const controller = new AbortController();
    for (const userId of new Set([loadReporter, loadTarget].filter(Boolean))) {
      Me.getPublicProfile(userId, { size: 1 }, undefined, controller.signal)
        .then(({ nickname }) => {
          if (!controller.signal.aborted) {
            setNicknames((current) => ({ ...current, [userId]: nickname }));
          }
        })
        .catch(() => {}); // The report remains available with the saved ID.
    }
    return () => controller.abort();
  }, [loadReporter, loadTarget]);
  return (
    <dl className="admin-report-identities">
      <dt>신고자</dt>
      <dd>{reportPartyLabel(reporterId, loadReporter ? nicknames[reporterId] : reporterNickname)}</dd>
      <dt>신고 대상</dt>
      <dd>{reportPartyLabel(targetAuthorId, loadTarget ? nicknames[targetAuthorId] : targetAuthorNickname)}</dd>
    </dl>
  );
}

function Tickets({ kind, id, admin = false, Conversation }) {
  const navigate = usePageNavigation();
  const report = kind === "reports",
    base = (admin ? "/admin/" : "/me/") + kind,
    title = (admin ? "" : "내 ") + (report ? "신고" : "문의"),
    key = useRequestKey();
  if (id === "new" && !report && !admin)
    return (
      <Simple title="문의 작성" back={base}>
        <Form
          label="문의 접수"
          onSave={async (d) => {
            await Member.createInquiry({
              ...d,
              requestId: key.get(JSON.stringify([d.title.trim(), d.content.trim()])),
            });
            navigate(base);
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
  if (id) return <TicketDetail {...{ report, admin, id, base, Conversation }} />;
  return <TicketList {...{ report, admin, title, base }} />;
}
function TicketReceipt({ item, report }) {
  const time = Date.parse(item.createdAt);
  return (
    <>
      {report ? "신고" : "문의"} #{item.id}
      {Number.isFinite(time) && (
        <> · <time dateTime={item.createdAt}>{activityTime.format(time)}</time></>
      )}
    </>
  );
}
function ReportProcessedAt({ status, processedAt }) {
  if (status === "PENDING" || typeof processedAt !== "string") return null;
  // ReportResponse uses an Instant. Date.parse also accepts ambiguous strings
  // and silently rolls a date such as February 30 into March.
  const instant = /^(\d{4}-\d{2}-\d{2})T(?:[01]\d|2[0-3]):\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;
  const day = instant.exec(processedAt)?.[1];
  if (!day) return null;
  const time = Date.parse(processedAt);
  if (!Number.isFinite(time) || new Date(day).toISOString().slice(0, 10) !== day) return null;
  return (
    <p>
      처리 일시 · <time dateTime={processedAt}>
        {new Date(time).toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" })}
      </time>
    </p>
  );
}
function TicketList({ report, admin, title, base }) {
  const [{ page, filter }, update] = useBoardView({ page: 0, filter: "" });
  const fetcher = admin
    ? report
      ? Support.listAdminReports
      : Support.listAdminInquiries
    : report
      ? Safety.listMyReports
      : Member.listMyInquiries;
  const s = useData(
    (signal) => fetcher({ page, size: 20, status: filter || undefined }, undefined, signal),
    [page, filter],
  );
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
          onChange={(e) => update({ filter: e.target.value, page: 0 })}
        >
          <option value="">전체</option>
          {Object.entries(Safety.REPORT_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      )}
      <PageRows
        s={s}
        page={page}
        set={(page) => update({ page })}
        render={(x) => (
          <Row
            to={base + "/" + x.id}
            title={x.title || x.reason}
            meta={
              !admin ? (
                <>
                  {report && Safety.REPORT_TARGETS[x.targetType] + " "}
                  <TicketReceipt item={x} report={report} />
                </>
              ) : report ? (
                <span className="admin-report-identities">
                  <span>신고자: {reportPartyLabel(x.reporterId, x.reporterNickname)}</span>
                  <span>신고 대상: {reportPartyLabel(x.targetAuthorId, x.targetAuthorNickname)}</span>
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
function TicketDetail({ id, report, admin, base, Conversation }) {
  const [selectedStatus, setSelectedStatus] = useState(null);
  const [alreadyProcessed, setAlreadyProcessed] = useState(false);
  const [saved, setSaved] = useState(null);
  const owner = useRef(getSessionRevision()).current;
  const check = useRequestScope();
  const review = useRef(null);
  const statusInput = useRef(null);
  useEffect(() => {
    if (saved?.review) review.current?.focus();
    else if (saved?.resumed) statusInput.current?.focus();
  }, [saved]);
  function resume(keep) {
    setSelectedStatus(keep ? saved.draft.status : null);
    setSaved({
      data: saved.data, revision: saved.revision + 1, resumed: true,
      draft: keep ? saved.draft : null,
    });
  }
  function clearReceipt() {
    if (saved?.showReceipt) setSaved({ ...saved, showReceipt: false });
  }
  const s = useData((sig) =>
    (admin
      ? report
        ? Support.getAdminReport
        : Support.getAdminInquiry
      : report
        ? Safety.getMyReport
        : Member.getMyInquiry)(
      id,
      undefined,
      sig,
    ),
  );
  // Keep denied data hidden through the retry until the new read starts.
  useEffect(() => { if (s.busy && saved?.error) setSaved(null); }, [s.busy, saved?.error]);
  return (
    <Simple title={report ? "신고 상세" : "문의 상세"} back={base}>
      {alreadyProcessed && (
        <p role="status">이미 처리된 신고예요. 최신 처리 결과를 확인해 주세요.</p>
      )}
      <Result state={saved ?? s}>
        {(x) => (
          <>
            <span className="tag">
              {
                (report ? Safety.REPORT_LABELS : Member.INQUIRY_LABELS)[
                  x.status
                ]
              }
            </span>
            {!admin && <small> <TicketReceipt item={x} report={report} /></small>}
            {!admin && report && <ReportProcessedAt status={x.status} processedAt={x.processedAt} />}
            <h2>{x.title || Safety.REPORT_TARGETS[x.targetType]}</h2>
            {admin && report && <AdminReportParties key={x.id} item={x} />}
            {admin && report && x.reviewPostId && (
              <Link className="button" to={"/admin/post-history/" + x.reviewPostId}>신고 게시글 검토</Link>
            )}
            <p className="prose">{x.content || x.reason}</p>
            {!saved?.review && x.answer && <p className="prose">답변 · {x.answer}</p>}
            {admin && x.target && (
              <p>
                {x.target.available
                  ? x.target.title || x.target.text
                  : "확인할 수 없는 대상"}
              </p>
            )}
            {admin && report && x.targetType === "CHAT_MESSAGE" && Conversation && (
              <Conversation key={x.id} report={x} />
            )}
            {admin && report && x.status !== "PENDING" && (
              <p className="prose">
                {x.resolutionNote ? "처리 메모 · " + x.resolutionNote : "처리 메모 없음"}
              </p>
            )}
            {alreadyProcessed && x.status === "PENDING" && (
              <button onClick={s.reload}>최신 상태 확인</button>
            )}
            {saved?.review && (
              <section className="inset" tabIndex={-1} ref={review} aria-label="문의 변경 확인">
                <p role="alert">작성 중 문의가 변경되어 저장하지 않았어요. 최신 처리 상태와 답변을 확인해 주세요.</p>
                <p className="prose">최신 상태 · {Member.INQUIRY_LABELS[x.status]}{"\n"}최신 답변 · {x.answer || "없음"}</p>
                <div className="actions">
                  <button type="button" onClick={() => resume(true)}>작성하던 내용 유지</button>
                  <button type="button" onClick={() => resume(false)}>최신 내용으로 바꾸기</button>
                </div>
              </section>
            )}
            {admin && (!report || (x.status === "PENDING" && !alreadyProcessed)) && (
              <Form
                key={saved?.revision ?? 0}
                label="처리 결과 저장"
                disabled={saved?.review}
                onSave={async (d) => {
                  clearReceipt();
                  try {
                    let updated;
                    if (report) updated = await Support.processReport(id, d);
                    else {
                      const result = await Support.saveReviewedInquiry(x, d, owner, check.start());
                      if (result.changed) {
                        setSaved({
                          data: result.changed, draft: d, review: true,
                          revision: (saved?.revision ?? 0) + 1,
                        });
                        return;
                      }
                      updated = result.saved;
                    }
                    const field = report ? "resolutionNote" : "answer";
                    const stored = (updated[field] ?? "").trim().replace(/\r\n/g, "\n");
                    const matches = stored === d[field].trim().replace(/\r\n/g, "\n");
                    // The PATCH returns the saved record. Only the target preview is GET-only.
                    setSaved({
                      data: report ? { ...updated, target: x.target } : updated,
                      revision: (saved?.revision ?? 0) + 1,
                      showReceipt: matches,
                      unconfirmed: matches ? null : d[field],
                    });
                    setSelectedStatus(null);
                  } catch (error) {
                    if (!report && [401, 403, 404].includes(error.status)) {
                      setSelectedStatus(null);
                      setSaved({ error, reload: s.reload });
                      return;
                    }
                    if (!report || error.status !== 409 || error.data?.code !== "REPORT_ALREADY_PROCESSED")
                      throw error;
                    setAlreadyProcessed(true);
                    s.reload();
                  }
                }}
              >
                <Field
                  label="처리 상태"
                  name="status"
                  ref={statusInput}
                  value={report ? "" : saved?.draft?.status ?? x.status}
                  onChange={(event) => {
                    clearReceipt();
                    setSelectedStatus(event.target.value);
                  }}
                  options={
                    report
                      ? [
                          ["", "처리 상태 선택"],
                          ["RESOLVED", "해결"],
                          ["DISMISSED", "기각"],
                        ]
                      : Object.entries(Member.INQUIRY_LABELS)
                  }
                />
                <Field
                  label={report ? "처리 메모" : "답변"}
                  name={report ? "resolutionNote" : "answer"}
                  type="textarea"
                  maxLength={report ? 1000 : 5000}
                  optional={report || (selectedStatus ?? x.status) !== "ANSWERED"}
                  onChange={clearReceipt}
                  value={report ? x.resolutionNote : saved?.draft?.answer ?? saved?.unconfirmed ?? x.answer}
                />
                <small>
                  {report ? "처리 메모는 선택 사항이에요." : "답변 완료로 처리할 때만 답변이 필요해요."}
                </small>
              </Form>
            )}
            {saved?.unconfirmed != null && (
              <p role="alert" className="error prose">
                {report
                  ? "처리 상태는 반영됐지만 저장된 메모가 입력과 달라요. 입력한 메모 · " + (saved.unconfirmed.trim() || "없음")
                  : "저장된 답변이 입력과 달라요. 작성한 답변을 입력란에 남겨 두었어요."}
              </p>
            )}
            {admin && <div role="status">{saved?.showReceipt && "처리 결과를 저장했어요."}</div>}
          </>
        )}
      </Result>
    </Simple>
  );
}
const notificationLabels = {
  pushEnabled: "전체 푸시",
  chatEnabled: "채팅 알림",
  errandEnabled: "심부름 알림",
  noticeEnabled: "공지 알림",
};

function NotificationSwitches({ values, names, label, save }) {
  const [edits, edit] = useState({});
  const [result, setResult] = useState("");
  const saveChanges = useSaveChanges(values, save);
  function change(name, checked) {
    setResult("");
    edit({ ...edits, [name]: checked });
  }
  return (
    <Form
      label={label}
      onSave={async () => {
        if (!(await saveChanges(edits))) {
          setResult("변경된 설정이 없어요.");
          return;
        }
        edit({});
        setResult("알림 설정을 저장했어요.");
      }}
    >
      {names.map((name) => (
        <label className="check" key={name}>
          <input
            type="checkbox"
            name={name}
            checked={edits[name] ?? values[name]}
            onChange={(event) => change(name, event.target.checked)}
          />
          {notificationLabels[name] || "이 기기에서 받기"}
        </label>
      ))}
      {result && <small role="status">{result}</small>}
    </Form>
  );
}

function AccountNotifications({ initial }) {
  const [values, setValues] = useState(initial);
  return (
    <NotificationSwitches
      values={values}
      names={Object.keys(notificationLabels).filter((name) => name in values)}
      save={async (edits) => setValues(await Settings.updateNotificationPreferences(edits))}
    />
  );
}

function NotificationDevice({ device, label, onUpdate, onRemove }) {
  const heading = React.useId();
  const [busy, setBusy] = useState(false);
  const updated = Date.parse(device.updatedAt);
  async function changeDevice(operation) {
    setBusy(true);
    try {
      await operation();
    } catch (error) {
      if (error.status !== 404 || error.data?.code !== "PUSH_DEVICE_NOT_FOUND") throw error;
      onRemove(label + " 기기를 찾을 수 없어 목록에서 제외했어요.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <fieldset className="inset" disabled={busy} aria-busy={busy}>
      <legend id={heading}><strong>{label}</strong></legend>
      {Number.isFinite(updated) && (
        <small>최근 변경 · <time dateTime={device.updatedAt}>
          {new Date(updated).toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" })}
        </time></small>
      )}
      {!device.registered && <p>푸시를 받으려면 앱에서 기기를 다시 등록해 주세요.</p>}
      <NotificationSwitches
        label="기기 설정 저장"
        values={device}
        names={["enabled", "chatEnabled", "errandEnabled"]}
        save={(edits) => changeDevice(async () => {
          onUpdate(await Settings.updatePushDevice(device.installationId, edits));
        })}
      />
      <Action
        aria-describedby={heading}
        revealError
        ask={`${label} 기기 등록을 해제할까요?`}
        fn={() => changeDevice(async () => {
          await Settings.deletePushDevice(device.installationId);
          onRemove(label + " 기기 등록을 해제했어요.");
        })}
      >
        등록 해제
      </Action>
    </fieldset>
  );
}

function deviceLabel(device, index, items) {
  const platform = device.platform === "IOS" ? "iOS" : device.platform === "ANDROID" ? "Android" : "모바일";
  const suffix = device.installationId.slice(-4);
  const duplicate = items.some((x) => x !== device && x.installationId.endsWith(suffix));
  return `${platform} · ${suffix}${duplicate ? " (기기 " + (index + 1) + ")" : ""}`;
}

function NotificationDevices({ initial }) {
  const [items, setItems] = useState(initial);
  const [removed, setRemoved] = useState(null);
  const notice = useRef(null);
  useEffect(() => {
    if (!removed || document.activeElement !== document.body) return;
    notice.current.focus({ preventScroll: true });
    notice.current.scrollIntoView({ block: "nearest" });
  }, [removed]);
  const rows = items.map((device, index) => {
    const id = device.installationId;
    return (
      <NotificationDevice
        key={id}
        device={device}
        label={deviceLabel(device, index, items)}
        onUpdate={(next) => setItems((list) => list.map((x) => x.installationId === id ? next : x))}
        onRemove={(message) => {
          setItems((list) => list.filter((x) => x.installationId !== id));
          setRemoved({ index, message });
        }}
      />
    );
  });
  // Keep the status at the removed device's position, before the next device's controls.
  rows.splice(removed?.index ?? 0, 0,
    <div key="removed" role="status" tabIndex={-1} ref={notice} className={removed ? "inset" : undefined}>
      {removed?.message}
    </div>,
  );
  return (
    <>
      {items.some((x) => !x.dispatchEnabled) && (
        <p>서버의 푸시 발송이 꺼져 있어 지금은 기기 알림을 받을 수 없어요.</p>
      )}
      {rows}
      {!items.length && <Empty>등록된 모바일 기기가 없어요.</Empty>}
    </>
  );
}

function Preferences() {
  const s = useData((sig) =>
      Settings.getNotificationPreferences(undefined, sig),
    ),
    devices = useData((sig) => Settings.listPushDevices(undefined, sig));
  return (
    <Simple title="알림 설정" back="/settings">
      <Result state={s}>{(values) => <AccountNotifications initial={values} />}</Result>
      <Section title="등록된 기기">
        <Result state={devices}>
          {(items) => <NotificationDevices initial={items} />}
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
    [linking, setLinking] = useState(false),
    { announce } = useApp();
  return (
    <Simple title="Google 계정 연결" back="/settings">
      <Field
        label="현재 비밀번호"
        type="password"
        autoComplete="current-password"
        value={pwd}
        controlled
        optional
        readOnly={linking}
        onChange={(e) => set(e.target.value)}
      />
      {pwd && (
        <Google
          onCredential={async (t, s) => {
            setLinking(true);
            try {
              await Auth.linkGoogleAccount(
                { currentPassword: pwd, googleIdToken: t },
                undefined,
                s,
              );
            } finally {
              setLinking(false);
            }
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
  const [changed, setChanged] = useState(false);
  const s = useData((sig) => Leave.previewWithdrawal(undefined, sig));
  return (
    <Simple title="회원 탈퇴" back="/settings">
      <Result state={s}>
        {(v) => (
          <>
            {changed && <p role="status">탈퇴 조건이 변경되어 다시 조회했습니다. 내용을 확인해 주세요.</p>}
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
                  try {
                    await Leave.confirmWithdrawal({
                      consent: d.consent === "on",
                      confirmationToken: v.confirmationToken,
                    });
                  } catch (error) {
                    if (error.status !== 409) throw error;
                    setChanged(true);
                    s.reload();
                    return;
                  }
                  signOut();
                  go("/login");
                }}
              >
                <p>
                  모집 중인 내 심부름{Number.isSafeInteger(v.matchingCount) && ` ${v.matchingCount}건`}은 자동 취소되고
                  대기 중인 내 신청{Number.isSafeInteger(v.pendingApplicationCount) && ` ${v.pendingApplicationCount}건`}은 철회됩니다.
                  게시글은 ‘탈퇴한 회원’으로 남습니다.
                </p>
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
  useEffect(() => {
    if (member) return;
    document.title = "이용 안내 · Haazy";
    document.querySelector(".publicpage")?.focus({ preventScroll: true });
  }, [member]);
  return (
    <Simple title="이용 안내" back={member ? (history.state?.fromSettings ? "/settings" : "/me") : undefined}>
      <GuideRows />
      {member && <GuideRows member />}
    </Simple>
  );
}
const guideNames = { terms: "이용약관", privacy: "개인정보처리방침", notices: "공지 안내" };
function GuideRows({ member = false }) {
  const s = useData((signal) => member
    ? Guides.getMemberGuides(undefined, signal)
    : Guides.getPublicGuides(signal), [member]);
  return (
    <Result state={s}>
      {(docs) => Object.entries(docs).map(([key, doc]) => (
        <div className="row" key={key}>
          <b>{guideNames[key]}</b>
          {doc.status === "CONFIGURED" ? (
            <a href={doc.url} target="_blank" rel="noreferrer" aria-label={guideNames[key] + " 문서 열기"}>
              문서 열기 ↗
            </a>
          ) : (
            <span>문서 준비 중</span>
          )}
        </div>
      ))}
    </Result>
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
  const navigate = usePageNavigation();
  const removal = useTask();
  const s = useData((sig) =>
    id === "new" ? {} : Notices.getNotice(id, undefined, sig),
  );
  return (
    <Simple title={edit ? "공지 작성·수정" : "공지사항"} back="/notices">
      <Result state={s}>
        {(n) =>
          edit ? (
            <Form
              onSave={async (d) => {
                const saved = await (id === "new"
                  ? Notices.createNotice(d)
                  : Notices.updateNotice(id, d));
                navigate("/notices/" + saved.id);
              }}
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
                  <RecordActions
                    task={removal}
                    editTo={"/notices/" + id + "/edit"}
                    ask="공지를 삭제할까요?"
                    remove={async () => {
                      await Notices.deleteNotice(id);
                      navigate("/notices");
                    }}
                  />
                </div>
              )}
            </>
          )
        }
      </Result>
    </Simple>
  );
}
const InboxSelection = React.createContext(null);
function InboxPage() {
  const { setInboxUntil } = useApp();
  const selection = useRef(null);
  const [{ page }, update] = useBoardView({ page: 0 });
  const [loading, setLoading] = useState("page");
  const [writes, setWrites] = useState(0);
  const s = useData(async (signal) => {
    if (signal.aborted) return;
    setLoading(current => current || "page");
    try {
      return await Inbox.listNotifications({ page, size: 20 }, undefined, signal);
    } finally {
      if (!signal.aborted) setLoading(null);
    }
  }, [page], { keepOnReload: true });
  // A receipt or invitation decision can trigger its own refresh. Do not
  // replace those rows until the user's action has resolved.
  function runAction(task, action) {
    setWrites(n => n + 1);
    return task.run(action).finally(() => setWrites(n => n - 1));
  }
  const busy = !!(loading || writes || s.busy || s.refreshing);
  const label = page ? "최신 알림 보기" : "알림 새로고침";
  function refresh() {
    if (busy) return;
    setLoading("manual");
    if (page) update({ page: 0 });
    else s.reload();
  }
  // Each inbox page already carries the server's notification deadline.
  useEffect(() => {
    setInboxUntil(s.data?.newUntil);
    return () => setInboxUntil(null);
  }, [s.data?.newUntil, setInboxUntil]);
  return (
    <InboxSelection.Provider value={{
      selection, runAction, refreshing: loading === "manual", refreshError: s.refreshError && !s.refreshing,
    }}>
      <Title title="알림함" action={
        <div className="between">
          <button type="button" className="iconbtn inbox-refresh" title={label} aria-label={label}
            aria-disabled={busy} aria-busy={!!loading} onClick={refresh}>
            <RefreshCw size={18} aria-hidden="true" />
          </button>
          <Link to="/settings/notifications" className="iconbtn" aria-label="알림 설정" title="알림 설정">
            <Cog size={18} aria-hidden="true" />
          </Link>
        </div>
      } />
      <PageRows
        s={s}
        page={page}
        set={(page) => update({ page })}
        render={(x, reload) => <InboxRow x={x} reload={reload} />}
      />
    </InboxSelection.Provider>
  );
}
const activityTime = new Intl.DateTimeFormat("ko-KR", {
  month: "long", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

function InboxRow({ x, reload }) {
  const { selection, refreshError, refreshing, runAction } = React.useContext(InboxSelection);
  const { announce } = useApp();
  const navigate = usePageNavigation();
  const [show, set] = useState(false),
    [marked, setMarked] = useState(false),
    [confirmed, setConfirmed] = useState(null),
    [stale, setStale] = useState(null);
  const read = marked || !!x.readAt;
  const task = useTask();
  const decision = useTask();
  const open = useRef(false);
  const latest = useRef(x);
  latest.current = x;
  const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const invite = x.type === "CHAT_INVITATION";
  const status = confirmed ?? x.invitationStatus;
  const disabled = refreshing || decision.busy || stale === x || (invite && status === "DECLINED" && read);
  function close() {
    open.current = false;
    set(false);
  }
  // Marking the invitation read refreshes the inbox. The new list can
  // already include a decision made on another device.
  useEffect(() => {
    if (!invite || decision.busy) return;
    if (status !== "PENDING") {
      decision.setError("");
      if (show) close();
    } else if (show && stale === x && refreshError) {
      // The retry action for a failed inbox refresh is outside the dialog.
      close();
    }
  }, [invite, show, status, decision.busy, stale, x, refreshError]);
  function decide(choice) {
    if (status !== "PENDING" || stale === x) return;
    runAction(decision, async () => {
      let result;
      try {
        result = await Chat.decideChatInvitation(x.id, choice);
      } catch (error) {
        if (!live.current) return;
        const conflict = error.status === 409 || error.data?.code === "CHAT_INVITATION_NOT_FOUND";
        if (conflict || isTemporaryReadError(error)) {
          // A receipt refresh may have replaced the row since the click.
          // Only a new inbox response can confirm the outcome of the decision.
          setStale(latest.current);
          if (conflict) close();
          reload();
        }
        throw error;
      }
      if (!live.current) return;
      if (result.roomId !== x.targetId) throw Error("초대 대상을 확인해주세요.");
      setConfirmed(result.status);
      if (open.current && choice === "ACCEPTED") go("/chats/" + result.roomId);
      else { close(); reload(); }
    });
  }
  function select() {
    if (disabled) return;
    // Reselecting a pending row changes the destination without sending another receipt.
    const key = x.source + "/" + x.id;
    selection.current = key;
    const isSelected = () => live.current && selection.current === key;
    if (invite && status === "PENDING") {
      open.current = true;
      set(true);
      if (!read) {
        runAction(task, async () => {
          await Inbox.markNotificationRead(x);
          if (!live.current) return;
          setMarked(true);
          reload();
        });
      }
      return;
    }
    runAction(task, async () => {
      const url =
        x.type === "NOTICE"
          ? "/notices/"
          : x.type === "CHAT_MESSAGE" ||
              (invite && status === "ACCEPTED")
            ? "/chats/"
            : x.type.startsWith("ERRAND_")
              ? "/errands/"
              : null;
      if (!read) {
        try {
          await Inbox.markNotificationRead(x);
          if (live.current) setMarked(true);
        } catch (error) {
          if (!isSelected()) return;
          if (!url || !isTemporaryReadError(error)) throw error;
          announce("알림 읽음 표시를 저장하지 못했어요.", url + x.targetId);
        }
      }
      if (!isSelected()) return;
      if (url) navigate(url + x.targetId);
      else reload();
    });
  }
  return (
    <div className="inboxrow" data-unread={!read}>
      <span className="action"><button type="button" data-page-item aria-busy={task.busy || decision.busy}
        aria-disabled={disabled} onClick={select}>
        <Bell size={18} />
        <span>
          <b>
            {x.title ||
              {
                CHAT_INVITATION: "채팅방 초대",
                CHAT_MESSAGE: "새 메시지",
                ERRAND_APPLICATION: "심부름 신청",
                NOTICE: "공지사항",
              }[x.type] ||
              "심부름 알림"}
          </b>
          {invite && (
            <small>채팅 초대 · {decision.busy ? "처리 중" : stale === x ? "상태 확인 필요" : {
              PENDING: "응답 대기", ACCEPTED: "수락함", DECLINED: "거절함",
            }[status]}</small>
          )}
          <small>
            <time dateTime={x.createdAt}>{activityTime.format(new Date(x.createdAt))}</time>
            {" · "}{read ? "읽음" : "읽지 않음"}
          </small>
        </span>
      </button>{!show && <><Feedback task={task} /><Feedback task={decision} /></>}</span>
      {show && <Invitation item={x} readError={task.error}
        decision={stale === x ? { ...decision, busy: true } : decision} decide={decide} close={close} />}
    </div>
  );
}
function Invitation({ item: x, readError, decision, decide, close }) {
  const dialog = useRef(null);
  const s = useData((sig) => Chat.getChatInvitation(x.id, undefined, sig), [x.id]);
  useEffect(() => {
    const el = dialog.current;
    const opener = el.closest(".inboxrow")?.querySelector("button");
    el.showModal();
    return () => {
      el.close();
      opener?.focus({preventScroll:true});
    };
  }, []);
  return (
    <dialog ref={dialog} className="invite-dialog" aria-label="채팅 초대" onCancel={(event) => { event.preventDefault(); close(); }}>
      <header><h2>채팅 초대</h2><button type="button" onClick={close}>닫기</button></header>
      {readError && <p role="alert">읽음 표시를 저장하지 못했어요.</p>}
      <Result state={s}>{(v) => <div>
        <strong>{v.roomName}</strong>
        {v.members.length > 0 && (
          <ul className="invite-members" aria-label="채팅방 참여자">
            {v.members.map((m) => <li key={m.id}>{memberLabel(m, v.members)}</li>)}
          </ul>
        )}
        <div className="actions" aria-busy={decision.busy}>
          <button aria-disabled={decision.busy} className="primary" onClick={() => !decision.busy && decide("ACCEPTED")}>
            초대 수락
          </button>
          <button aria-disabled={decision.busy} onClick={() => !decision.busy && decide("DECLINED")}>
            초대 거절
          </button>
        </div>
        <Feedback task={decision} reveal />
      </div>}</Result>
    </dialog>
  );
}

export { Menu, Simple, Tickets };
