import { chatRead, saveChats } from "../services/chatStorage";
import { ClearChats } from "./offlineChats";
import { ChatReport } from "./chatReport";
import { ChatSearch } from "./chatSearch";
import React, { useState, useEffect, useLayoutEffect, useMemo, useRef } from "react";
import {
  MessageCircle,
  Settings,
  Users,
  UserRound,
  X,
  Plus,
  RefreshCw,
  Send,
  ImagePlus,
  ArrowUpRight,
} from "lucide-react";
import { Chat, Media, Me } from "../data";
import { watchChatRooms } from "../services/api/chat/chatRealtime";
import { EarlierControls, useEarlierMessages } from "./earlierMessages";
import { chatPageSize, takeChatPage } from "../services/initialChatPage";
import { datedMessages, memberLabel, messageSender, roomDate, roomInitial, roomOptions } from "../services/chatLabels";
import { isTemporaryReadError } from "../services/listCache";
import { readSharedPost } from "../routes/sharedPost";
import { ROUTES } from "../routes/routes";
import { MessageRow } from "./messageActions";
import { useChatReply } from "./useChatReply";
import { useReplyJump } from "./useReplyJump";
import { quotedText } from "../services/chatReply";
import {
  useApp,
  Link,
  go,
  usePageNavigation,
  Title,
  Avatar,
  Section,
  Row,
  Result,
  Empty,
  SearchBox,
  Form,
  Field,
  Action,
  Feedback,
  useTask,
  useData,
  useBoardView,
  useBoardPaging,
  Pager,
  Extras,
  useRequestKey,
  useRequestScope,
  useMediaQuery,
} from "./common";
import { FilePick } from "./photos";
import { appendDraftPhotos, ChatAttachments, ChatPhotos } from "./chatAlbum";
// Invitation outcomes outlive individual search results.
const InviteFailures = React.createContext([]);

export function ChatPages({ parts: [_, id, mode] }) {
  const wide = useMediaQuery("(min-width: 1000px)");
  const entry = mode || id === "new" ? null : id ?? "rooms";
  const [view, update] = useBoardView({ page: 0, q: "" }, "listView", entry);
  if (id === "new") return <NewRoom />;
  if (mode === "members") return <Members id={id} />;
  if (!wide && !id) return <Rooms view={view} update={update} />;
  return (
    <div className={wide ? "chatdesk" : "chatmobile"}>
      {wide && <Rooms wide active={id} view={view} update={update} />}
      {id && (
        <div key="conversation" className={wide ? "roomdetail" : undefined}>
          <Room key={id} id={id} />
        </div>
      )}
    </div>
  );
}
function messageRows(messages, term, members) {
  const matches = term ? (m) => (readSharedPost(m.text)?.title ?? m.text).toLowerCase().includes(term) : null;
  return datedMessages(messages, matches).map((row) => ({
    ...row, sender: messageSender(row.message, members),
  }));
}

function roomPreview(text) {
  const post = readSharedPost(text);
  if (post) return post.board + " · " + post.title;
  return text || "대화를 시작해 보세요.";
}

// Polling replaces every room object. Only the visible fields of a row
// determine its initial, preview and date. Keep navigation outside the memo.
const RoomSummary = React.memo(function RoomSummary({ name, lastMessage, unread, updatedAt }) {
  return (
    <>
      <span className="roomavatar" aria-hidden="true">
        {roomInitial(name)}
      </span>
      <span className="rowbody">
        <strong title={name}>{name}</strong>
        <small>{roomPreview(lastMessage)}</small>
      </span>
      {unread ? (
        <span className="unreaddot" role="img" aria-label="새 메시지" />
      ) : (
        <small>{roomDate(updatedAt)}</small>
      )}
    </>
  );
});

function roomPrompt(state, hasRooms, term, page) {
  if (state.busy) return "대화방을 불러오고 있어요.";
  if (state.error) return "목록에서 다시 시도해 주세요.";
  if (hasRooms) return "대화방을 선택해 주세요.";
  if (term) return "다른 검색어로 찾아보세요.";
  if (page > 0) return "이전 페이지에서 대화방을 찾아보세요.";
  return "친구와 대화를 시작해 보세요.";
}

function Rooms({ wide, active, view: { page, q, showInfo = false }, update }) {
  const state = useData(
    loadRooms,
    [page],
    { keepOnReload: true },
  );
  const reading = useRef(null);
  const scheduled = useRef();
  const manual = useRef(false);
  const [refreshing, setRefreshing] = useState(false);
  const busy = !!(refreshing || state.busy || state.refreshing);
  function refresh() {
    if (busy || manual.current) return;
    manual.current = true;
    setRefreshing(true);
    // Join a slow poll. Otherwise this read covers any event still waiting
    // in the debounce window, so there is no need for a second request.
    if (!reading.current) {
      clearTimeout(scheduled.current);
      scheduled.current = undefined;
      state.reload();
    }
  }
  function loadRooms(signal) {
    const ticket = chatRead();
    const request = (!active && page === 0 ? takeChatPage(signal) : undefined) ??
      Chat.fetchConversationPage({ page, size: chatPageSize, signal });
    reading.current = request;
    return request.then(data => {
      if (!signal.aborted) saveChats(ticket, data.content);
      return data;
    }).finally(() => {
      if (reading.current !== request) return;
      reading.current = null;
      if (manual.current && !signal.aborted) {
        manual.current = false;
        setRefreshing(false);
      }
    });
  }
  const [list, turn] = useBoardPaging(page, state.data?.page !== page, update);
  // A membership change can remove this page between polls. A search that
  // merely hides the rows on a valid page must leave the page alone.
  const lastPage = state.data?.page === page && page > 0 &&
    !state.data.content.length && page >= state.data.totalPages
    ? Math.max(0, state.data.totalPages - 1)
    : null;
  useEffect(() => {
    if (lastPage === null) return;
    if (document.activeElement === document.body) turn(lastPage);
    else update({ page: lastPage });
  }, [lastPage, turn, update]);
  const term = q.trim().toLowerCase();
  // Search what the row displays. Shared links include a hidden route and ID.
  const rooms = state.data?.content.filter((x) =>
    !term || x.name.toLowerCase().includes(term) ||
    (x.lastMessage && roomPreview(x.lastMessage).toLowerCase().includes(term)),
  ) ?? [];
  const reload = useRef(state.reload);
  reload.current = state.reload;
  const ids = state.data?.page === page ? state.data.content.map((r) => r.id).sort().join(",") : "";
  useEffect(() => {
    let closed = false;
    const tick = () => {
      // Do not restart a slow request for every event. Collect updates into
      // one follow-up, even when messages arrive faster than the request.
      if (scheduled.current !== undefined) return;
      scheduled.current = setTimeout(async () => {
        try {
          await reading.current;
          if (!closed) reload.current();
        } catch {
          // useData reports this failure. Leave recovery to retry or polling.
        } finally {
          if (!closed) scheduled.current = undefined;
        }
      }, 250);
    };
    const live = ids && watchChatRooms({
      onUpdate: tick,
      onReady: () => {},
      onUnavailable: () => {},
    });
    if (live) live.setRooms(ids.split(","));
    const poll = setInterval(() => {
      if (!document.hidden && !manual.current) tick();
    }, 10000);
    return () => {
      closed = true;
      if (live) live.close();
      clearTimeout(scheduled.current);
      scheduled.current = undefined;
      clearInterval(poll);
    };
  }, [ids]);
  // Keep a live conversation and its draft independent of list management.
  const labels = !active && showInfo ? new Map(roomOptions(rooms)) : null;
  const content = (
    <>
      <Title
        title="채팅"
        action={
          <div className="between">
            <button type="button" className="iconbtn room-refresh"
              title="대화방 목록 새로고침" aria-label="대화방 목록 새로고침"
              aria-busy={busy} aria-disabled={busy} onClick={refresh}>
              <RefreshCw size={18} aria-hidden="true" />
            </button>
            <Link className="primary" to="/chats/new">
              <Plus size={17} /> 대화 시작
            </Link>
          </div>
        }
      />
      {!active && <ClearChats />}
      <div className="room-search"><SearchBox
        value={q}
        onChange={(q) => update({ q })}
        placeholder="현재 페이지 방 이름·최근 메시지 검색"
      />
        {!active && (
          <button type="button" className="iconbtn" title="대화방 정보 버튼 표시"
            aria-label="대화방 정보 버튼 표시" aria-pressed={showInfo}
            onClick={() => update({ showInfo: !showInfo })}>
            <Settings size={19} aria-hidden="true" />
          </button>
        )}
      </div>
      <div className="panel roomlist" ref={list}>
        <Result state={lastPage === null ? state : { busy: true }}>
          {(r) => (
            <>
              {rooms.map((x) => (
                <div className="roomline" key={x.id}>
                  <Link
                    className="roomrow"
                    aria-current={
                      String(active) === String(x.id) ? "page" : undefined
                    }
                    to={"/chats/" + x.id}
                  >
                    <RoomSummary name={x.name} lastMessage={x.lastMessage}
                      unread={x.unread} updatedAt={x.updatedAt} />
                  </Link>
                  {labels && (
                    <Link className="iconbtn" to={"/chats/" + x.id + "/members"}
                      title="대화방 정보" aria-label={labels.get(x.id) + " 대화방 정보"}>
                      <Users size={18} aria-hidden="true" />
                    </Link>
                  )}
                </div>
              ))}
              {!rooms.length && (
                <Empty>
                  {term ? "검색 결과가 없어요." : page > 0 ? "이 페이지에 대화방이 없어요." : "참여 중인 대화방이 없어요."}
                </Empty>
              )}
              <Pager page={page} set={turn} more={r.hasNext} />
            </>
          )}
        </Result>
      </div>
    </>
  );
  if (!wide) return content;
  return (
    <>
      <aside className="roomrail" aria-label="대화방 목록">
        {content}
      </aside>
      {!active && (
        <div className="pickroom">
          <img src="/brand/logo-char.svg" alt="" />
          <h2>{roomPrompt(state, rooms.length > 0, term, page)}</h2>
          <Link to="/chats/new" className="button">
            새 대화 시작
          </Link>
        </div>
      )}
    </>
  );
}
function Candidates({ pick, disabledFor, statusFor, action = "선택", directTask }) {
  const [q, set] = useState(""),
    [term, find] = useState(""),
    [recipient, select] = useState(null),
    state = useData(
      (s) => (term ? Chat.searchChatCandidates(term, undefined, s) : []),
      [term],
    );
  const failures = React.useContext(InviteFailures);
  return (
    <>
      <form
        className="tools"
        onSubmit={(e) => {
          e.preventDefault();
          find(q.trim());
        }}
      >
        <SearchBox label="회원 이름" value={q} onChange={(value) => {
          set(value);
          if (value.trim() !== term) {
            find("");
            select(null);
          }
        }} />
        <button disabled={!q.trim()}>회원 검색</button>
      </form>
      {term && <Result state={state}>
        {(list) =>
          list.length
            ? list.map((m) => {
              const status = statusFor?.(m);
              const failure = failures.find((item) => item.id === m.id);
              return (
                <div className="row candidate" key={m.id}>
                  <b id={"candidate-" + m.id}>
                    {memberLabel(m, list)}
                    {status && <small> · {status}</small>}
                  </b>
                  <Action
                    revealError
                    aria-describedby={"candidate-" + m.id}
                    feedback={failure && <Feedback task={failure} reveal />}
                    disabled={!!status || disabledFor?.(m)}
                    fn={() => {
                      if (directTask) select(m.id);
                      return pick(m, memberLabel(m, list));
                    }}
                  >
                    {action}
                  </Action>
                  {directTask && recipient === m.id && <Feedback task={directTask} reveal />}
                </div>
              );
            })
            : <Empty>일치하는 회원이 없어요.</Empty>
        }
      </Result>}
      {failures.map((item) =>
        term && state.data?.some((m) => m.id === item.id) ? null : <Feedback key={item.id} task={item} />
      )}
    </>
  );
}
function NewRoom() {
  const [group, setGroup] = useState(false),
    [members, set] = useState([]),
    creation = useTask(),
    request = useRequestScope();
  const full = members.length >= Chat.MAX_GROUP_PARTICIPANTS;
  function openRoom(create) {
    return creation.run(async () => {
      const signal = request.start();
      const room = await create(signal);
      if (!signal.aborted) go("/chats/" + room.id);
    });
  }
  return (
    <>
      <Title title="대화 시작" back="/chats" />
      <fieldset className="panel editor" disabled={creation.busy}>
        <div className="seg">
          {["1:1 대화", "그룹 채팅"].map((n, i) => (
            <button
              key={n}
              aria-pressed={group === !!i}
              onClick={() => {
                if (group !== !!i) creation.setError("");
                setGroup(!!i);
              }}
            >
              {n}
            </button>
          ))}
        </div>
        <Candidates
          directTask={group ? null : creation}
          disabledFor={() => group && full}
          statusFor={(m) => group && members.some((x) => x.id === m.id) ? "선택됨" : ""}
          pick={(m, label) => {
            if (!group) return openRoom((signal) => Chat.openDirectChat(m.id, undefined, signal));
            set((prev) =>
              prev.length >= Chat.MAX_GROUP_PARTICIPANTS || prev.some((x) => x.id === m.id)
                ? prev
                : [...prev, { ...m, label }],
            );
          }}
        />
        <div hidden={!group}>
          <div className="actions">
            {members.map((m) => {
              const label = m.label === m.nickname ? memberLabel(m, members) : m.label;
              return (
                <button
                  key={m.id}
                  aria-label={label + " 선택 취소"}
                  onClick={() => set(members.filter((x) => x.id !== m.id))}
                >
                  {label} ×
                </button>
              );
            })}
          </div>
          <small role="status">
            {members.length}명 선택 · {full
              ? "선택할 수 있는 최대 인원이에요."
              : `그룹 대화에 2~${Chat.MAX_GROUP_PARTICIPANTS}명을 선택해 주세요.`}
          </small>
          <Form
            disabled={!group || members.length < 2}
            label="그룹 만들기"
            onSave={(d) =>
              openRoom((signal) => Chat.createChatRoomByIds({
                name: d.name,
                participantIds: members.map((m) => m.id),
              }, undefined, signal))
            }
          >
            <Field name="name" label="채팅방 이름" maxLength={100} />
          </Form>
        </div>
        {group && <Feedback task={creation} reveal />}
      </fieldset>
    </>
  );
}
function Members({ id }) {
  const navigate = usePageNavigation();
  const state = useData((s) => Chat.getChatRoom(id, undefined, s));
  const [sending, setSending] = useState([]);
  const [leaving, setLeaving] = useState(false);
  return (
    <>
      <Title title="대화방 정보" back={history.state?.fromList ? "/chats" : "/chats/" + id} />
      <Result state={state}>
        {(room) => (
          <div className="panel article">
            <h2>{room.name}</h2>
            {room.members.map((m) => (
              <Row
                key={m.id}
                to={m.available === false ? null : "/members/" + m.id}
                title={memberLabel(m, room.members)}
                icon={Users}
              />
            ))}
            {!room.members.length && room.participantCount > 0 && (
              <p>참여자 {room.participantCount}명 · 닉네임 정보 없음</p>
            )}
            {room.canInvite && (
              <Invite id={id} members={room.members} leaving={leaving} sending={sending} setSending={setSending} />
            )}
            <Action
              ask="채팅방에서 나갈까요?"
              kind="danger"
              disabled={sending.length > 0}
              fn={async () => {
                setLeaving(true);
                try {
                  await Chat.leaveChatRoom(id);
                  navigate("/chats");
                } finally {
                  setLeaving(false);
                }
              }}
            >
              채팅방 나가기
            </Action>
          </div>
        )}
      </Result>
    </>
  );
}
function Invite({ id, members, leaving, sending, setSending }) {
  const [sent, setSent] = useState("");
  const [confirmed, setConfirmed] = useState([]);
  const [failures, setFailures] = useState([]);
  const pending = useData(async (signal) => {
    try {
      return await Chat.listPendingChatInvites(id, undefined, signal);
    } catch (error) {
      if (error.status === 405) return null;
      throw error;
    }
  });
  useEffect(() => {
    if (pending.busy) return;
    setFailures((items) => items
      .filter((item) => !pending.data?.some((m) => m.id === item.id))
      .map((item) => item.checking ? { ...item, checking: false } : item));
  }, [pending.busy, pending.data, pending.error]);
  const visibleFailures = pending.busy ? [] : failures.filter((item) => !item.checking);
  return (
    <Section title="멤버 초대">
      <InviteFailures.Provider value={visibleFailures}>
        <Candidates
          action="초대 보내기"
          disabledFor={() => leaving || pending.busy || !!pending.error}
          statusFor={(m) => {
            if (members.some((member) => member.id === m.id)) return "참여 중";
            if (sending.includes(m.id)) return "전송 중";
            if (pending.data?.some((x) => x.id === m.id)) return "초대 대기";
            if (!pending.data && confirmed.includes(m.id)) return "초대 보냄";
          }}
          pick={async (m, label) => {
            setSending((ids) => [...ids, m.id]);
            setFailures((items) => items.filter((item) => item.id !== m.id));
            setSent("");
            try {
              await Chat.inviteChatParticipant(id, m.id);
              setConfirmed((ids) => [...ids, m.id]);
              setSent(label + "님에게 초대를 보냈어요.");
              pending.reload();
            } catch (error) {
              // Search results may have unmounted while the invite was in flight.
              const uncertain = error.status == null || error.status < 400 ||
                error.status === 409 || isTemporaryReadError(error);
              const checking = uncertain && pending.data !== null;
              const issue = { id: m.id, checking, error: label + "님 초대 · " + (error.message || "다시 시도해주세요.") };
              setFailures((items) => [...items, issue]);
              if (checking) pending.reload();
            } finally {
              setSending((ids) => ids.filter((value) => value !== m.id));
            }
          }}
        />
      </InviteFailures.Provider>
      {sent && <p role="status">{sent}</p>}
      <Result state={pending}>
        {(list) => {
          if (list === null) return <small>이 서버에서는 전체 초대 대기 명단을 제공하지 않습니다.</small>;
          // The room and invitation list can be captured on either side of an acceptance.
          const waiting = new Map(list.map((m) => [m.id, m]));
          for (const member of members) waiting.delete(member.id);
          const invitees = [...waiting.values()];
          return invitees.map((m) => (
            <Row
              key={m.id}
              to={"/members/" + m.id}
              title={"초대 대기 · " + memberLabel(m, invitees)}
              icon={Users}
            />
          ));
        }}
      </Result>
    </Section>
  );
}
function useVisibleRead(id, history, query, known) {
  const latest = useRef(null);
  const [viewed, setViewed] = useState("0");
  useEffect(() => {
    const end = history.messages.at(-1)?.id;
    if (!latest.current || !end || !known || document.hidden || typeof IntersectionObserver !== "function" ||
        Chat.compareChatIds(end, known) <= 0 || Chat.compareChatIds(end, viewed) <= 0) return;
    // A poll can finish while the user is reading older messages or filtering the list.
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.target === latest.current && !document.hidden && entry.isIntersecting && entry.intersectionRect.height > 0) {
        observer.disconnect();
        setViewed(end);
      }
    });
    observer.observe(latest.current);
    return () => observer.disconnect();
  }, [history, query, known, viewed]);
  const receipt = useData(
    (signal) => viewed !== "0" && Chat.markChatRead(id, viewed, signal),
    [id, viewed],
  );
  return { latest, receipt };
}
const roomUnavailable = (error) => error?.status === 403 || error?.status === 404;

// The snapshot decides membership. For IDs it still includes, an older
// revision must not restore a photo whose deletion was already confirmed.
function orderedHistory(snapshot, previous = []) {
  const known = new Map(previous.map((message) => [message.id, message]));
  const rows = new Map();
  for (const message of snapshot) {
    const current = rows.get(message.id) ?? known.get(message.id);
    const older = current && (current.revision > message.revision ||
      (current.revision === message.revision &&
        ((current.photo?.deletedAt && !message.photo?.deletedAt) || (current.contentDeletedAt && !message.contentDeletedAt))));
    rows.set(message.id, older || sameFields(current, message, true) ? current : message);
  }
  return [...rows.values()].sort((a, b) => Chat.compareChatIds(a.id, b.id));
}

// The API can change sender labels or photo metadata without bumping a
// message revision. Compare every normalized field before reusing the rows.
function sameFields(left, right, checkPhoto = false) {
  if (left === right) return true;
  if (!left || !right) return false;
  const keys = Object.keys(left);
  return keys.length === Object.keys(right).length && keys.every((key) =>
    Object.hasOwn(right, key) && (left[key] === right[key] ||
      (checkPhoto && key === "photo" && sameFields(left.photo, right.photo)) ||
      (checkPhoto && key === "additionalPhotos" && left[key]?.length === right[key]?.length &&
        left[key]?.every((part, i) => sameFields(part, right[key][i])))),
  );
}

function refreshedHistory(list, previous) {
  const next = orderedHistory(list, previous);
  const same = next.length === previous.length && next.every((item, i) => item === previous[i]);
  // Visibility and scroll anchoring still need a new snapshot after every
  // successful poll, even when the presentation can reuse its message list.
  return { messages: same ? previous : next };
}

function rowTop(row, scroller) {
  return row.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
}

const SenderAvatar = React.memo(function SenderAvatar({ id, label, avatarId, large = false }) {
  // Use just the last digits for colour so even long IDs stay exact.
  const tone = id ? Number(id.slice(-2)) % 5 : null;
  return (
    <span className="sender-avatar" data-tone={tone}>
      <Avatar id={avatarId} large={large}
        fallback={id ? roomInitial(label) : <UserRound size={20} />} />
    </span>
  );
});

function SenderProfile({ id, close }) {
  const dialog = useRef(null);
  const profile = useData((signal) => Me.getPublicProfile(id, { size: 1 }, undefined, signal), [id]);
  useLayoutEffect(() => {
    const el = dialog.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog ref={dialog} className="sender-profile" aria-label="회원 프로필"
      onCancel={(event) => { event.preventDefault(); close(); }}>
      <button type="button" onClick={close} aria-label="프로필 닫기"><X size={20} /></button>
      <Result state={profile}>{(user) => (
        <>
          <SenderAvatar id={user.id} avatarId={user.avatarId} label={user.nickname} large />
          <h2>{user.nickname}</h2>
          <small>{user.tier}</small>
          {user.introduction && <p>{user.introduction}</p>}
        </>
      )}</Result>
    </dialog>
  );
}

function SenderButton({ sender }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="sender-button" type="button" aria-haspopup="dialog"
        aria-label={sender.label + "님 프로필 보기"} onClick={() => setOpen(true)}>
        <SenderAvatar {...sender} />
      </button>
      {open && <SenderProfile id={sender.id} close={() => setOpen(false)} />}
    </>
  );
}

function MessageArrival({ messages, ready, userId }) {
  const newest = useRef(null);
  const [arrival, setArrival] = useState(null);
  useEffect(() => {
    if (!ready) {
      newest.current = null;
      setArrival(null);
      return;
    }
    const last = messages.at(-1)?.id ?? "0";
    const previous = newest.current;
    if (previous !== null && Chat.compareChatIds(last, previous) <= 0) return;
    newest.current = last;
    // Do not read the initial history, the user's own sends, or search results aloud.
    if (previous === null) return;
    const count = messages.filter((message) =>
      Chat.compareChatIds(message.id, previous) > 0 && message.senderId !== String(userId),
    ).length;
    if (count) setArrival({ id: last, count });
  }, [messages, ready, userId]);
  return (
    <div className="sr" aria-live="polite" aria-atomic="true">
      {arrival && <span key={arrival.id}>새 메시지 {arrival.count}개가 도착했어요.</span>}
    </div>
  );
}

// Only count active peers in the current room. Read positions are server IDs,
// which can be larger than Number.MAX_SAFE_INTEGER.
function outgoingReads(messages, members, userId) {
  const peers = members?.filter((m) => m.id !== userId && m.available !== false);
  if (!peers?.length) return {};
  const cursor = peers.reduce((min, peer) =>
    Chat.compareChatIds(peer.lastReadMessageId, min) < 0 ? peer.lastReadMessageId : min,
    peers[0].lastReadMessageId);
  let pending = false;
  for (let i = messages.length - 1; i >= 0; i--) {
    const message = messages[i];
    if (message.senderId !== userId) continue;
    if (Chat.compareChatIds(message.id, cursor) <= 0) return { id: message.id, pending };
    pending = true;
  }
  return { pending };
}

function Room({ id }) {
  // The desktop room list and the message search can share a history entry.
  const [{ q }, saveFilter] = useBoardView({ q: "" }, "messageFilter");
  const search = (q) => saveFilter({ q });
  const activeQuery = useRef(null);
  const picker = useRef(null);
  const editor = useRef(null);
  const delivery = useRequestScope();
  const details = useRef(null);
  const room = useData((signal) => {
    const ticket = chatRead();
    details.current = Chat.getChatRoom(id, undefined, signal).then(value => {
      if (!signal.aborted) saveChats(ticket, [value]);
      return value;
    });
    return details.current;
  }, [id], { keepOnReload: true }),
    { user } = useApp(),
    [history, setHistory] = useState({ messages: [] }),
    [draft, write] = useState(""),
    [photos, setPhotos] = useState([]),
    albumRequests = useRequestKey(),
    [failure, setFailure] = useState(null),
    [connection, setConnection] = useState("연결 중"),
    [ready, setReady] = useState(false),
    task = useTask(),
    textRequests = useRequestKey(),
    writes = useRef(0),
    reload = useRef(),
    scroller = useRef(),
    flow = useRef(),
    historyAnchor = useRef(null),
    follow = useRef(true),
    composing = useRef(false),
    [unseen, setUnseen] = useState(false);
  const snapshot = useRef([]);
  const { messages } = history;
  const err = failure?.error;
  const unavailable = roomUnavailable(room.error) || roomUnavailable(err);
  const canSend = ready && !unavailable;
  const read = useMemo(() => outgoingReads(messages, room.data?.members, String(user.id)),
    [messages, room.data?.members, user.id]);
  const metadata = useRef(null);
  metadata.current = {
    reload: room.reload, members: room.data?.members,
    pending: read.pending, retry: !!room.refreshError && !room.refreshing,
  };
  const term = q.trim().toLowerCase();
  const recentResults = useMemo(() => {
    return messageRows(messages, term, room.data?.members);
  }, [messages, term, room.data?.members]);
  const { latest, receipt } = useVisibleRead(id, history, q, room.data?.lastReadMessageId);
  function toLatest() {
    if (!scroller.current) return;
    follow.current = true;
    scroller.current.scrollTop = scroller.current.scrollHeight;
    setUnseen(false);
  }
  const earlier = useEarlierMessages(id, unavailable, setFailure, orderedHistory);
  const { reply, startReply, clearReply, observeReply, checkReply } =
    useChatReply(editor, messages, earlier.page?.rows);
  const results = useMemo(() => earlier.page
    ? messageRows(earlier.page.rows ?? [], term, room.data?.members)
    : recentResults,
  [earlier.page, recentResults, term, room.data?.members]);
  const browsing = useRef(false);
  useLayoutEffect(() => {
    if (earlier.before) {
      follow.current = false;
      scroller.current.scrollTop = 0;
      scroller.current.focus({ preventScroll: true });
    } else if (browsing.current && !unavailable && !term) {
      toLatest();
    }
    browsing.current = !!earlier.before;
  }, [earlier.before]);
  function showLatest() {
    jump.cancel();
    if (earlier.before) {
      earlier.close();
      // Check the latest snapshot again before marking newly visible rows read.
      reload.current?.();
    }
    follow.current = true;
    if (q) search("");
    else toLatest();
    scroller.current?.focus({ preventScroll: true });
  }
  useLayoutEffect(() => {
    activeQuery.current = q;
    // Clearing a filter can add rows below the old end of the list.
    if (!q.trim() && follow.current && !browsing.current) toLatest();
    return () => { activeQuery.current = null; };
  }, [q]);
  const jump = useReplyJump({ id, unavailable, messages, earlier, q, search, scroller, follow });
  const observeJump = jump.observe;
  useEffect(() => {
    const view = window.visualViewport;
    const root = document.documentElement;
    const resize = () => {
      const height = view?.height ?? innerHeight;
      root.style.setProperty("--chat-view", height + "px");
      // Focus also changes on a button press. Only resize for a shorter viewport.
      root.toggleAttribute("data-compact-chat", height < 460 || innerHeight - height > 90);
    };
    resize();
    window.addEventListener("resize", resize);
    view?.addEventListener("resize", resize);
    const observer = new ResizeObserver(() => {
      if (follow.current && !browsing.current && scroller.current) scroller.current.scrollTop = scroller.current.scrollHeight;
    });
    observer.observe(flow.current);
    observer.observe(scroller.current);
    return () => {
      window.removeEventListener("resize", resize);
      view?.removeEventListener("resize", resize);
      root.style.removeProperty("--chat-view");
      root.removeAttribute("data-compact-chat");
      observer.disconnect();
    };
  }, []);
  useEffect(() => {
    if (unavailable) {
      setHistory({ messages: [] });
      setReady(false);
      setUnseen(false);
      setConnection("연결 중단");
      return;
    }
    setConnection("연결 중");
    const c = new AbortController();
    let reading = false,
      again = false,
      live;
    async function refresh() {
      if (c.signal.aborted) return;
      if (reading) {
        again = true;
        return;
      }
      reading = true;
      setFailure((current) => current && { ...current, retrying: true });
      const before = writes.current;
      const openPage = earlier.control.current;
      try {
        const ticket = chatRead();
        const list = await Chat.fetchChatMessages({
          conversationId: id,
          signal: c.signal,
        });
        if (c.signal.aborted || before !== writes.current) return;
        if (openPage && openPage === earlier.control.current) openPage.refresh();
        const first = !follow.current && !browsing.current && flow.current?.querySelector(".msg");
        if (first) {
          historyAnchor.current = { first, top: rowTop(first, scroller.current), query: activeQuery.current };
        }
        const next = refreshedHistory(list, snapshot.current);
        snapshot.current = next.messages;
        saveChats(ticket, [{ id }], next.messages);
        setHistory(next);
        setReady(true);
        setFailure(null);
      } catch (e) {
        if (roomUnavailable(e)) again = false;
        if (!c.signal.aborted) setFailure({ error: e, retrying: false });
      } finally {
        reading = false;
        if (again) {
          again = false;
          refresh();
        }
      }
    }
    reload.current = refresh;
    refresh();
    const refreshVisible = () => {
      if (!document.hidden) refresh();
    };
    // A receipt is a hint. Confirm group membership and positions together,
    // without reloading message history or restarting a slow room request.
    let infoTimer, disconnected = false, missed = false;
    function syncInfo() {
      if (document.hidden) {
        missed = true;
        return;
      }
      if (infoTimer !== undefined) return;
      infoTimer = setTimeout(async () => {
        try {
          await details.current;
        } catch (error) {
          if (!isTemporaryReadError(error)) return;
        } finally {
          infoTimer = undefined;
        }
        if (c.signal.aborted) return;
        missed = document.hidden;
        if (!missed) metadata.current.reload();
      }, 250);
    }
    function resume() {
      refreshVisible();
      const { pending, retry } = metadata.current;
      if (!document.hidden && (missed || retry || (disconnected && pending))) syncInfo();
    }
    live = watchChatRooms({
      onReady: () => {
        setConnection("실시간 연결");
        if (disconnected) syncInfo();
        disconnected = false;
        refresh();
      },
      onUpdate: (_, message, update) => {
        if (message) {
          observeReply(message);
          observeJump(message);
          return refreshVisible();
        }
        if (update.readerId === String(user.id)) return;
        const member = metadata.current.members?.find((m) => m.id === update.readerId);
        if (member && (member.available === false ||
            Chat.compareChatIds(update.position, member.lastReadMessageId) <= 0)) return;
        syncInfo();
      },
      onUnavailable: () => {
        disconnected = !document.querySelector('meta[name="haazy-fixture"]');
        setConnection(disconnected ? "주기 조회" : "저장된 대화");
      },
    });
    live.setRooms([id]);
    const timer = setInterval(resume, Chat.CHAT_REFRESH_INTERVAL_MS);
    document.addEventListener("visibilitychange", resume);
    return () => {
      reload.current = null;
      c.abort();
      live.close();
      clearInterval(timer);
      clearTimeout(infoTimer);
      document.removeEventListener("visibilitychange", resume);
    };
  }, [id, unavailable, user.id, observeReply, observeJump]);
  useLayoutEffect(() => {
    // Browser scroll anchoring skips the very top. Correct only the remaining
    // shift if older rows were inserted above the same message and its divider moved.
    const anchor = historyAnchor.current;
    historyAnchor.current = null;
    if (!anchor || follow.current || anchor.query !== q || !anchor.first.isConnected ||
        anchor.first === flow.current.querySelector(".msg")) return;
    scroller.current.scrollTop += rowTop(anchor.first, scroller.current) - anchor.top;
  }, [history, q]);
  const lastId = messages.at(-1)?.id;
  useLayoutEffect(() => {
    if (!lastId) return;
    if (follow.current && latest.current) toLatest();
    else setUnseen(true);
  }, [lastId]);
  const applyConfirmed = React.useCallback((message) => {
    if (!reload.current) return;
    observeReply(message);
    observeJump(message);
    const deletion = message.photo?.deletedAt || message.contentDeletedAt;
    if (deletion) earlier.control.current?.deleted(message);
    // A successful write or lookup contains the validated message. An older poll
    // must not undo it while the follow-up read is pending or unavailable.
    writes.current++;
    const list = snapshot.current;
    if (!deletion || list.some(item => item.id === message.id)) {
      snapshot.current = orderedHistory([...list, message]);
      setHistory({ messages: snapshot.current });
      saveChats(chatRead(), [{ id }], [message], true);
    }
    reload.current();
  }, [id, observeReply, observeJump]);
  useEffect(() => {
    if (unavailable) {
      delivery.cancel();
      clearReply();
    }
  }, [unavailable, delivery.cancel, clearReply]);
  function cancelReply() {
    clearReply();
    editor.current?.focus();
  }
  const replyToMessageId = room.data?.replyReferenceSupported ? reply?.id : undefined;
  const body = Chat.normalizeChatText(draft);
  const content = quotedText(reply?.excerpt, body);
  const excess = content.length - Chat.CHAT_MESSAGE_LIMIT;
  // A rolling server update must never turn an unacknowledged album into
  // two new requests. Keep the negotiated capability for this room session.
  const seenAlbums = useRef(false);
  const albumSupported = seenAlbums.current || room.data?.albumSupported === true;
  useLayoutEffect(() => {
    if (albumSupported) seenAlbums.current = true;
  }, [albumSupported]);
  const photo = photos[0];
  const submittable = canSend && !task.busy && excess <= 0 && (!!body || (!!photo && !reply))
    && (!(photo || reply) || !!room.data);

  async function send() {
    jump.cancel();
    const signal = delivery.start();
    if (reply) {
      await checkReply(signal, applyConfirmed);
      if (signal.aborted) return;
    }
    function confirmed(message) {
      if (q && activeQuery.current === q) search("");
      earlier.close();
      follow.current = true;
      applyConfirmed(message);
    }
    // Never split a multi-image draft or downgrade an unconfirmed album request.
    if (photos.length > 1 || (photo && body && albumSupported)) {
      if (!albumSupported) throw new Error("이 대화방에서는 아직 사진 묶음을 보낼 수 없어요.");
      const key = JSON.stringify([photos.map(item => item.requestId), content, reply?.id]);
      const message = await Media.sendChatAlbum({
        conversationId: id, images: photos, content, replyToMessageId, requestId: albumRequests.get(key), signal,
      });
      if (signal.aborted) return;
      albumRequests.confirm(key);
      setPhotos([]);
      write("");
      clearReply();
      confirmed(message);
      return;
    }
    // Older servers only support a single photo and a separate text request.
    if (photo) {
      const message = await Media.sendChatPhoto({
        conversationId: id, image: photo, requestId: photo.requestId, signal,
      });
      if (signal.aborted) return;
      setPhotos([]);
      confirmed(message);
    }
    if (!body || signal.aborted) return;
    try {
      if (photo && reply) {
        await checkReply(signal, applyConfirmed);
        if (signal.aborted) return;
      }
      const key = JSON.stringify([content, reply?.id]);
      const message = await Chat.createChatMessage({
        conversationId: id, content, replyToMessageId, requestId: textRequests.get(key), signal,
      });
      if (signal.aborted) return;
      textRequests.confirm(key);
      write("");
      clearReply();
      // The first acknowledgement already returned to the latest page.
      if (photo) applyConfirmed(message);
      else confirmed(message);
    } catch (error) {
      if (signal.aborted) return;
      if (photo) throw new Error("사진은 보냈어요. 글 전송을 확인하지 못했어요. 글만 다시 보내 주세요.", { cause: error });
      throw error;
    }
  }
  function renderChatHeader() {
    return (
      <>
        <div className="tools">
          <span className="statuspill" title={connection} data-live={connection === "실시간 연결"}>{connection}</span>
          <ChatSearch query={q} search={search} results={results} scroller={scroller} follow={follow} ready={canSend} />
          {unseen && <button className="latestmsg" onClick={showLatest}><span>새 메시지 보기</span> ↓</button>}
        </div>
        {unavailable ? (
          <div className="chatnotice" role="alert">
            대화방을 찾을 수 없거나 참여 중인 대화방이 아니에요.
            <button onClick={() => { room.reload(); setFailure(null); }}>다시 확인</button>
          </div>
        ) : err && (
          <div className="chatnotice" role="alert">
            {err.message}{" "}
            <button disabled={failure.retrying} aria-busy={failure.retrying} onClick={() => reload.current()}>
              다시 확인
            </button>
          </div>
        )}
        {!unavailable && receipt.error && (
          <div className="chatnotice" role="alert">
            읽음 표시를 저장하지 못했어요. <button onClick={receipt.reload}>읽음 다시 시도</button>
          </div>
        )}
        {jump.notice}
        <MessageArrival ready={ready && !unavailable} messages={messages} userId={user.id} />
      </>
    );
  }
  // Keep the entire scroll content stable during typing and unchanged polls.
  const loadingHistory = !ready && !err && !unavailable;
  const messageFlow = useMemo(
    () => {
      return (
        <div className="messageflow" ref={flow}>
          {loadingHistory && <p>대화를 불러오는 중…</p>}
          {ready && !results.length && (
            !earlier.page && <Empty>{term ? "검색 결과가 없어요." : "첫 메시지를 보내보세요."}</Empty>
          )}
          {ready && !unavailable && (
            <EarlierControls earlier={earlier} messages={messages} showLatest={showLatest} searching={!!term} />
          )}
          {earlier.page?.rows?.length > 0 && !results.length && <Empty>검색 결과가 없어요.</Empty>}
          {results.map(({ message: m, divider, time, sender, continued }) => {
            const own = !m.system && m.senderId === String(user.id);
            const shared = readSharedPost(m.text);
            const dest =
              shared &&
              {
                [ROUTES.HOME]: "/community/",
                [ROUTES.ERRAND_DETAIL]: "/errands/",
                [ROUTES.LOST_FOUND_DETAIL]: "/lost/",
              }[shared.href.pathname] +
                (shared.href.params.id || shared.href.params.postId);
            return (
              <React.Fragment key={m.id}>
                {divider && <div className="chatdate" role="separator" aria-label={divider}>{divider}</div>}
                <MessageRow message={m} own={own} title={shared?.title}
                  continued={continued} label={own ? "내 메시지" : sender.label + "님의 메시지"}
                  clockOffset={room.data?.clockOffset ?? 0}
                  renderProfile={!own && continued && sender.id && (close =>
                    <SenderProfile key={sender.id} id={sender.id} close={close} />)}
                  textLink={shared && <Link to={dest}>
                    {shared.title} <ArrowUpRight size={14} />
                  </Link>}
                  bubbleRef={!earlier.before && m.id === lastId ? latest : null}
                  onReply={startReply} onJump={jump.open}
                  onRemove={async () => applyConfirmed(await Media.deleteChatPhoto(id, m.id))}
                  onDeleteText={async () => applyConfirmed(await Chat.deleteChatText(id, m.id))}
                  sender={!own && !continued && <>
                    {sender.id ? <SenderButton key={sender.id} sender={sender} /> : <SenderAvatar {...sender} />}
                    <small>{sender.label}</small>
                  </>}
                  meta={<>
                    {time}
                    {read.id === m.id && <span className="read-receipt">읽음</span>}
                    {!own && <ChatReport id={m.id} sender={sender} />}
                  </>}>
                  {m.photo && !m.photo.deletedAt ? <ChatPhotos message={m} /> : null}
                </MessageRow>
              </React.Fragment>
            );
          })}
        </div>
      );
    },
    [loadingHistory, ready, term, results, user.id, id, lastId, latest, applyConfirmed, startReply, jump.open, read.id, room.data?.clockOffset],
  );
  return (
    <>
      <Title
        title={unavailable ? "대화방" : room.data?.name || "대화방"}
        back="/chats"
        action={!unavailable &&
          <Link className="button" to={"/chats/" + id + "/members"}>
            <Users size={17} /> 대화방 정보
          </Link>
        }
      />
      {room.error && !unavailable && (
        <div className="chatnotice" role="alert">
          대화방 정보를 불러오지 못했어요.
          <button onClick={room.reload}>다시 시도</button>
        </div>
      )}
      <section className="chatbox" onKeyDown={jump.onKeyDown}>
        {renderChatHeader()}
        <div className="messages" ref={scroller} role="region" aria-label="대화 내용" tabIndex={0} onScroll={({currentTarget: el}) => {
          // A compact match near the bottom can fall within the auto-follow
          // threshold even while the user is reading an older search result.
          const nearEnd = el.scrollHeight - el.clientHeight - el.scrollTop < 36;
          follow.current = nearEnd && !(term && el.querySelector('.bubble[aria-current="true"]'));
          if (follow.current && latest.current) setUnseen(false);
        }}>
          {messageFlow}
        </div>
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            if (submittable && !composing.current) task.run(send);
          }}
        >
          {reply && (
            <div className="reply-preview" role="status">
              <strong>답장</strong>
              <span title={reply.excerpt}>{reply.excerpt}</span>
              <button type="button" aria-label="답장 취소" disabled={task.busy} onClick={cancelReply}>
                <X size={16} aria-hidden="true" />
              </button>
            </div>
          )}
          {photo && (
            <ChatAttachments photos={photos} busy={task.busy} remove={key => {
              setPhotos(current => current.filter(item => item.requestId !== key));
              task.setError("");
              picker.current?.focus();
            }} />
          )}
          <span className="sr" id="chat-attachment" role="status">
            {photo && `사진 ${photos.length}장 첨부 대기`}
          </span>
          <FilePick
            inputRef={picker}
            describedBy="chat-attachment"
            multiple={albumSupported}
            disabled={task.busy || unavailable || !room.data}
            onFiles={files => task.run(async () => {
              if (!files.length) return;
              if (!albumSupported) setPhotos([]);
              setPhotos(await appendDraftPhotos(albumSupported ? photos : [], files));
            })}
          />
          <input
            aria-label="메시지"
            ref={editor}
            placeholder={reply ? "답장을 입력하세요" : "메시지를 입력하세요"}
            disabled={unavailable}
            readOnly={task.busy}
            maxLength={Chat.CHAT_MESSAGE_LIMIT}
            onCompositionStart={() => { composing.current = true; }}
            onCompositionEnd={() => { composing.current = false; }}
            onKeyDown={(e) => {
              const ime = composing.current || e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229;
              if (e.key === "Enter" && ime) e.preventDefault();
              if (e.key === "Escape" && reply && !ime && !task.busy) cancelReply();
            }}
            value={draft}
            onChange={(e) => write(e.target.value)}
          />
          <button
            className="primary"
            aria-label="메시지 보내기"
            disabled={!submittable}
          >
            <Send size={18} />
          </button>
          {excess > 0 && <p className="error" role="alert">인용문을 포함해 1,000자까지 보낼 수 있어요. 글을 {excess}자 줄여 주세요.</p>}
          <Feedback task={task} />
        </form>
      </section>
    </>
  );
}
