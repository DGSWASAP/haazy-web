import React, { useEffect, useLayoutEffect, useState, useRef } from "react";
import {
  Pencil,
  HandHelping,
  MessagesSquare,
  ScanSearch,
  Heart,
  MapPin,
  ArrowRight,
  BookOpen,
  Share2,
  MessageSquarePlus,
} from "lucide-react";
import { C, E, L, AI, Chat, Safety } from "../data";
import { getErrandStatusLabel } from "../constants/errands";
import { getLostStatusLabel } from "../constants/lostFound";
import { ROUTES } from "../routes/routes";
import { sharedPostMessage } from "../routes/sharedPost";
import { requestPhoto } from "../services/api/photoResponse";
import { currentListCache, isTemporaryReadError } from "../services/listCache";
import { roomOptions } from "../services/chatLabels";
import { communityBoardQuery, communityPageSize, readCommunityBoard } from "../services/communityBoard";
import {
  useApp,
  Link,
  go,
  usePageNavigation,
  useData,
  useListData,
  useBoardView,
  useBoardPaging,
  Result,
  Empty,
  Title,
  Section,
  Row,
  SearchBox,
  Pager,
  Field,
  Form,
  Action,
  RecordActions,
  Feedback,
  useTask,
  Extras,
  SecureImage,
  FilePick,
  asset,
  useRequestKey,
  useRequestScope,
  uuid,
  fmt,
  date,
} from "./common";
import { matchesBoardText, readErrandPage } from "../services/boardSearch";
import { ErrandCard, PostRow } from "./home";
import { FoundCard } from "./explore";
import { Workflow } from "./workflow";
const names = { community: "커뮤니티", errands: "심부름", lost: "분실물" };
const detail = {
  community: C.getPost,
  errands: E.getErrand,
  lost: L.getLostItem,
};
const target = {
  community: "COMMUNITY_POST",
  errands: "ERRAND",
  lost: "LOST_ITEM",
};
export function Boards({ parts: [kind, id, op] }) {
  if (kind === "write")
    return (
      <>
        <Title title="글쓰기" />
        <div className="panel">
          {[
            [MessagesSquare, "community", "커뮤니티 글"],
            [HandHelping, "errands", "심부름 요청"],
            [ScanSearch, "lost", "분실·습득물 등록"],
          ].map(([icon, k, n]) => (
            <Row key={k} icon={icon} to={"/" + k + "/new"} title={n} />
          ))}
        </div>
      </>
    );
  if (!id) return <BoardList kind={kind} />;
  if (id === "new") return <Editor kind={kind} />;
  return <Existing kind={kind} id={id} edit={op === "edit"} />;
}
function BoardList({ kind }) {
  const [{page, q, type}, update] = useBoardView({page:0, q:"", type:""});
  const size = communityPageSize;
  const keyword = q.trim();
  const query = kind === "community" ? communityBoardQuery(page)
    : kind === "lost" ? ["items"] : ["board", page, size, keyword];
  const state = useListData(kind, query,
    async (s) => {
      if (kind === "community") return readCommunityBoard(page, s);
      if (kind === "errands") {
        const d = await readErrandPage(page, size, keyword, s);
        return { items: d.content, more: page + 1 < d.totalPages };
      }
      return L.listLostItems(undefined, s);
    },
  );
  const [list, turn] = useBoardPaging(page, state.busy, update);
  return (
    <>
      <Title
        title={names[kind]}
        action={
          <Link to={"/" + kind + "/new"} className="primary">
            <Pencil size={17} /> 글쓰기
          </Link>
        }
      />
      <div className="tools">
        <SearchBox
          value={q}
          onChange={(v) => {
            update({page: kind === "community" || v.trim() === keyword ? page : 0, q:v});
          }}
          placeholder={
            kind === "community"
              ? "현재 페이지 게시글 검색"
              : kind === "lost"
                ? "제목·내용·장소 검색"
                : "제목 또는 키워드로 검색"
          }
        />
        {kind === "lost" && (
          <select
            aria-label="분실·습득 유형"
            value={type}
            onChange={(e) => update({type:e.target.value})}
          >
            <option value="">전체</option>
            <option value="LOST">분실물</option>
            <option value="FOUND">습득물</option>
          </select>
        )}
      </div>
      <Result state={state}>
        {(data) => {
          const { items, more } = kind === "lost" ? { items: data, more: false } : data;
          const rows = items.filter(
            (x) => (!type || x.type === type) && (kind === "errands" || matchesBoardText(x, q)),
          );
          return (
            <>
              <h2 className="sr" aria-live="polite" aria-atomic="true">
                {keyword || type ? "검색 결과" : "게시글 목록"} · {page + 1}페이지에 {rows.length}개
              </h2>
              {rows.length ? (
                <div
                  ref={list}
                  className={
                    kind === "community" ? "panel communitylist" : "boardtiles"
                  }
                >
                  {rows.map((x, i) =>
                    kind === "community" ? (
                      <PostRow key={x.id} p={x} />
                    ) : kind === "errands" ? (
                      <ErrandCard key={x.id} item={x} index={i} />
                    ) : (
                      <FoundCard key={x.id} item={x} />
                    ),
                  )}
                </div>
              ) : (
                <Empty>{q.trim() || type ? "검색 결과가 없어요." : undefined}</Empty>
              )}
              <Pager page={page} set={turn} more={more} />
            </>
          );
        }}
      </Result>
    </>
  );
}
function Existing({ kind, id, edit }) {
  const navigate = usePageNavigation();
  const change = useTask();
  const [write, setWrite] = useState(null);
  const { user } = useApp(),
    state = useData((s) => detail[kind](id, undefined, s), [kind, id]);
  const progress = useRef(null);
  const restoreProgress = useRef(false);
  const composer = useRef(null);
  const [counts, setCounts] = useState(null);
  const [sendingComment, setSendingComment] = useState(false);
  useLayoutEffect(() => {
    if (state.busy || !restoreProgress.current) return;
    restoreProgress.current = false;
    if (document.activeElement === document.body) progress.current?.focus();
  }, [state.data, state.error, state.busy]);
  return (
    <Result state={state}>
      {(x) => {
        // A stale version cannot be edited or deleted. A fresh read supplies
        // a new object and releases the lock even if its ID hasn't changed.
        const status = write?.item === x ? write.status : null;
        const updating = status === "pending";
        const setUpdating = (status) => setWrite(status ? { item: x, status } : null);
        const owner = String(x.authorId ?? x.requesterId) === String(user.id);
        const editable =
          owner &&
          (kind !== "errands" || x.status === "MATCHING") &&
          (kind !== "lost" || !["CLOSED", "COMPLETED"].includes(x.status));
        if (edit)
          return editable ? (
            <Editor kind={kind} item={x} />
          ) : (
            <p>수정할 수 없는 글입니다.</p>
          );
        return (
          <>
            <Title title={x.title} back={"/" + kind} action={kind === "community" && (
              <CommentShortcut input={composer} counts={counts} disabled={sendingComment} />
            )} />
            <article className="panel article">
              <div className="meta">
                <img className="bylinepic" alt="" src="/brand/logo.webp" />
                <span className="tag">
                  {kind === "errands"
                    ? getErrandStatusLabel(x.workflowStatus || x.status)
                    : kind === "lost"
                      ? getLostStatusLabel(x)
                      : x.category}
                </span>
                {(x.authorId ?? x.requesterId) && (
                  <Link to={"/members/" + (x.authorId ?? x.requesterId)}>
                    {x.name || x.requesterNickname || "작성자 프로필"}
                  </Link>
                )}{" "}
                {x.time || date(x.createdAt)}
              </div>
              {kind === "errands" && <h2>{fmt(x.price)} P</h2>}
              <Gallery kind={kind} item={x} />
              <p className="prose">{x.body || x.content}</p>
              {x.location && (
                <p>
                  <MapPin size={15} /> {x.location} {x.occurredDate}{" "}
                  {x.occurredTime}
                </p>
              )}
              {x.characteristics && <p>{x.characteristics}</p>}
              <div className="actions">
                {kind === "community" && <Likes id={id} />}
                {!owner && kind !== "community" && (
                  <Action
                    fn={async () => {
                      const open = kind === "errands" ? Chat.openErrandInquiry : Chat.openLostItemInquiry;
                      const room = await open(id);
                      navigate("/chats/" + room.id);
                    }}
                  >
                    문의 채팅
                  </Action>
                )}
                {editable && (
                  <RecordActions
                    task={change}
                    disabled={!!status}
                    editTo={"/" + kind + "/" + id + "/edit"}
                    remove={async () => {
                      await {
                        community: C.deletePost,
                        errands: E.deleteErrand,
                        lost: L.deleteLostItem,
                      }[kind](id);
                      navigate("/" + kind);
                    }}
                    complete={kind === "lost" && (async () => {
                      await L.completeLostItem(id);
                      state.reload();
                    })}
                  />
                )}
                {!owner && (
                  <Link
                    className="button"
                    to={"/me/report?type=" + target[kind] + "&id=" + id}
                  >
                    신고
                  </Link>
                )}
              </div>
              <Share kind={kind} item={x} />
            </article>
            {kind === "community" && (
              <Comments id={id} input={composer} setCounts={setCounts} setSending={setSendingComment} />
            )}
            {kind === "errands" && (
              <Workflow
                item={x}
                headingRef={progress}
                after={(restore = false) => {
                  restoreProgress.current = restore;
                  state.reload();
                }}
                updating={updating || change.busy}
                setUpdating={setUpdating}
              />
            )}
          </>
        );
      }}
    </Result>
  );
}
function Gallery({ kind, item, remove, disabled, feedbackFor }) {
  const photos =
    kind === "community"
      ? item.imageUrls.map((url, i) => ({ url, id: i + 1 }))
      : kind === "errands"
        ? E.getErrandPhotos(item)
        : item.photos;
  return (
    <div className="gallery">
      {photos.map((p, i) => (
        <div key={p.id}>
          <SecureImage
            label={item.title + " 사진 " + (i + 1)}
            load={(s) =>
              kind === "community"
                ? C.getCommunityPhoto(item.id, p.url, s)
                : kind === "errands"
                  ? requestPhoto(p.url, undefined, s)
                  : L.getLostPhoto(item.id, p.id, undefined, s)
            }
          />
          {remove && (
            <button type="button" disabled={disabled} onClick={(event) => {
              if (window.confirm(`등록한 ${i + 1}번 사진을 지금 삭제할까요? 글 수정 저장과 별도로 처리돼요.`))
                remove(p.id, event.currentTarget);
            }}>
              등록한 {i + 1}번 사진 삭제
            </button>
          )}
          {feedbackFor?.(p.id)}
        </div>
      ))}
    </div>
  );
}
function Likes({ id }) {
  const [unconfirmed, setUnconfirmed] = useState(null);
  const s = useData(async (signal) =>
    Promise.all([
      C.getMyLike(id, undefined, signal),
      C.getLikeCount(id, undefined, signal),
    ]),
  );
  async function toggle(liked) {
    const cache = currentListCache();
    setUnconfirmed(null);
    try {
      await (liked ? C.unlikePost : C.likePost)(id);
    } catch (error) {
      if (!isTemporaryReadError(error) || error.status === 429) throw error;
      // The write may have succeeded. Check the current state before
      // offering the same action again, without repeating the write.
      cache.invalidate("community");
      setUnconfirmed({ previous: s.data, expected: !liked });
    }
    s.reload();
  }
  return (
    <Result state={s}>
      {([liked, n]) => (
        <>
          <Action aria-pressed={liked} disabled={unconfirmed?.previous === s.data} fn={() => toggle(liked)}>
            <Heart size={16} fill={liked ? "currentColor" : "none"} /> 좋아요{" "}
            {n.count}
          </Action>
          {unconfirmed && unconfirmed.previous !== s.data && unconfirmed.expected !== liked && (
            <small className="error" role="alert">좋아요 변경이 확인되지 않았어요. 다시 시도해주세요.</small>
          )}
        </>
      )}
    </Result>
  );
}
function Share({ kind, item }) {
  const [open, set] = useState(null);
  return (
    <div className="share">
      <button onClick={() => set(!open)} aria-expanded={!!open}>
        <Share2 size={15} /> 공유
      </button>
      {open !== null && <SharePicker kind={kind} item={item} open={open} />}
    </div>
  );
}
function SharePicker({ kind, item, open }) {
  const rooms = useData((s) => Chat.fetchConversations({ signal: s }), [], { keepOnReload: true }),
    key = useRequestKey(),
    sharing = useRequestScope(),
    copying = useRequestScope(),
    [manual, setManual] = useState(false),
    address = useRef(null),
    link = location.origin + location.pathname,
    reopen = useRef(false),
    [shared, setShared] = useState(""),
    { announce } = useApp();
  useEffect(() => {
    if (!open) {
      // Only cancel navigation. A sent request may still reach the room.
      sharing.cancel();
      copying.cancel();
      reopen.current = true;
    } else if (reopen.current) {
      rooms.reload();
    }
  }, [open]);
  return (
    <div className="inset" hidden={!open}>
      <Action
        fn={async () => {
          const view = copying.start();
          try {
            await navigator.clipboard.writeText(link);
            if (view.aborted) return;
            setManual(false);
            announce("웹 링크를 복사했어요.");
          } catch {
            if (view.aborted) return;
            setManual(true);
            address.current?.focus();
          }
        }}
      >
        웹 링크 복사
      </Action>
      {manual && (
        <label className="field">
          <span role="status">자동으로 복사할 수 없어요. 아래 링크를 직접 복사해 주세요.</span>
          <input
            ref={address}
            aria-label="게시글 웹 링크"
            value={link}
            readOnly
            autoFocus
            onFocus={(e) => e.currentTarget.select()}
          />
        </label>
      )}
      {shared && <p role="status">공유했어요. <Link to={"/chats/" + shared}>대화방 보기</Link></p>}
      <Result state={rooms}>
        {(list) =>
          list.length ? (
            <Form
              label="채팅으로 공유"
              onSave={async (d) => {
                setShared("");
                const view = sharing.start();
                const path = {
                  errands: ROUTES.ERRAND_DETAIL,
                  lost: ROUTES.LOST_FOUND_DETAIL,
                  community: ROUTES.HOME,
                }[kind];
                await Chat.createChatMessage({
                  conversationId: d.room,
                  content: sharedPostMessage({
                    title: item.title,
                    path,
                    params: { id: item.id, postId: item.id },
                  }),
                  requestId: key.get(d.room),
                });
                key.confirm(d.room);
                if (view.aborted) setShared(d.room);
                else go("/chats/" + d.room);
              }}
            >
              <ShareDestination rooms={list} />
            </Form>
          ) : (
            <Empty>공유할 대화방이 없어요.</Empty>
          )
        }
      </Result>
    </div>
  );
}
function ShareDestination({ rooms }) {
  const [room, setRoom] = useState("");
  const options = roomOptions(rooms);
  const destination = options.find(([id]) => String(id) === room)?.[1];
  // The native selector resets when a refresh removes the chosen option.
  useLayoutEffect(() => {
    if (room && !destination) setRoom("");
  }, [room, destination]);
  return (
    <>
      <Field
        name="room"
        label="공유할 대화방"
        value=""
        options={[["", "대화방 선택"], ...options]}
        onChange={(event) => setRoom(event.target.value)}
      />
      {destination && (
        <small>
          <strong>{destination}</strong> 대화방에 이 글의 링크를 보냅니다.
        </small>
      )}
    </>
  );
}
function commentText(value) {
  const content = value.trim();
  if (!content) throw Error("내용을 입력해 주세요.");
  return content;
}
function CommentShortcut({ input, counts, disabled }) {
  let total = null;
  if (counts) {
    total = 0;
    for (const { n } of counts.values()) {
      if (n == null) { total = null; break; }
      total += n;
    }
  }
  return (
    <button type="button" className="comment-shortcut" disabled={disabled}
      aria-label="댓글 작성으로 이동" aria-controls="post-comment" aria-describedby="comment-count"
      onClick={() => input.current?.focus()}>
      <MessageSquarePlus size={15} aria-hidden="true" /> 댓글
      <span id="comment-count" aria-live="polite">
        {total == null ? (
          <><span aria-hidden="true">—</span><span className="sr">개수 미확인</span></>
        ) : fmt(total) + "개"}
      </span>
    </button>
  );
}
// A full read includes replies. Retain a newer thread read if the older
// full request finishes last. Only keep threads whose root still exists.
function fullCounts(previous, { list, order }) {
  const counts = new Map([[null, { n: 0, order }]]);
  for (const row of list) {
    const key = row.parentId == null ? null : String(row.parentId);
    if (counts.get(key)?.order > order) continue;
    counts.set(key, { n: (counts.get(key)?.n ?? 0) + 1, order });
    if (key === null) {
      const thread = String(row.id);
      const latest = previous?.get(thread);
      if (latest?.order > order) counts.set(thread, latest);
      else if (!counts.has(thread)) counts.set(thread, { n: 0, order });
    }
  }
  return counts;
}
function Comments({ id, input, setCounts, setSending }) {
  const sequence = useRef(0);
  const s = useData(async (signal) => ({
    order: ++sequence.current,
    list: await C.listComments(id, undefined, signal),
  }), [id], { keepOnReload: true });
  useEffect(() => {
    setCounts(previous => s.data && !s.refreshError ? fullCounts(previous, s.data) : null);
  }, [s.data, s.refreshError, setCounts]);
  return (
    <Section title="댓글">
      <div className="panel article">
        <Form
          label="댓글 등록"
          resetOnSuccess
          onSave={async (d) => {
            const content = commentText(d.content);
            setSending(true);
            try {
              await C.createComment(id, content);
              s.reload();
            } finally {
              setSending(false);
            }
          }}
        >
          <Field ref={input} id="post-comment" name="content" label="댓글" maxLength={1000} />
        </Form>
        <Result state={s}>
          {({ list }) =>
            list
              .filter((x) => x.parentId == null)
              .map((x) => (
                <Comment key={x.id} x={x} post={id} after={s.reload} setCounts={setCounts} sequence={sequence} />
              ))
          }
        </Result>
      </div>
    </Section>
  );
}
function Comment({ x, post, parent, after, setCounts, sequence }) {
  const { user } = useApp(),
    change = useTask(),
    [expanded, setExpanded] = useState(null);
  const mine = String(x.authorId) === String(user.id);
  function update(write) {
    return change.run(async () => {
      await write();
      after();
    });
  }
  return (
    <div className="comment">
      <strong>
        {x.authorId ? (
          <Link to={"/members/" + x.authorId}>
            {x.authorNickname || "작성자 프로필"}
          </Link>
        ) : (
          x.authorNickname || "탈퇴한 사용자"
        )}
      </strong>
      <p>{x.content}</p>
      <div className="actions">
        {!parent && (
          <button aria-expanded={!!expanded} onClick={() => setExpanded(!expanded)}>
            답글 {expanded ? "닫기" : "보기"}
          </button>
        )}
        {mine ? (
          <>
            <Extras title="내용 수정">
              <Form
                disabled={change.busy}
                onSave={(d) => update(() => C.updateComment(post, x.id, commentText(d.content)))}
              >
                <Field
                  name="content"
                  label={parent ? "답글 내용" : "댓글 내용"}
                  value={x.content}
                  maxLength={1000}
                />
              </Form>
            </Extras>
            <Action
              disabled={change.busy}
              ask="댓글을 삭제할까요?"
              fn={() => update(() => parent
                ? C.deleteReply(post, parent, x.id)
                : C.deleteComment(post, x.id))}
            >
              삭제
            </Action>
            <Feedback task={change} />
          </>
        ) : (
          <Link to={"/me/report?type=COMMUNITY_COMMENT&id=" + x.id}>신고</Link>
        )}
      </div>
      {/* Mount on first use, then keep the draft and any pending submission while collapsed. */}
      {expanded !== null && (
        <Replies id={post} parent={x.id} expanded={expanded} setCounts={setCounts} sequence={sequence} />
      )}
    </div>
  );
}
function setThreadCount(setCounts, key, n, order) {
  setCounts(current => {
    if (!current?.has(key) || current.get(key).order > order) return current;
    return new Map(current).set(key, { n, order });
  });
}
function Replies({ id, parent, expanded, setCounts, sequence }) {
  const key = String(parent);
  const started = useRef(0);
  const s = useData(
    (signal) => {
      started.current = ++sequence.current;
      return C.listReplies(id, parent, undefined, signal);
    },
    [id, parent],
    { keepOnReload: true, enabled: expanded },
  );
  useEffect(() => {
    if (s.busy) return;
    const n = s.refreshError ? null : s.data?.length ?? null;
    setThreadCount(setCounts, key, n, started.current);
  }, [s.busy, s.data, s.refreshError, key, setCounts]);
  function reload() {
    // A collapsed thread waits until the next expansion to read its replies.
    setThreadCount(setCounts, key, null, ++sequence.current);
    s.reload();
  }
  return (
    <div className="inset" hidden={!expanded}>
      <Result state={s}>
        {(a) =>
          a.map((x) => (
            <Comment
              key={x.id}
              x={x}
              post={id}
              parent={parent}
              after={reload}
            />
          ))
        }
      </Result>
      <Form
        label="답글 등록"
        resetOnSuccess
        onSave={async (d) => {
          await C.createReply(id, parent, commentText(d.content));
          reload();
        }}
      >
        <Field name="content" label="답글" maxLength={1000} />
      </Form>
    </div>
  );
}
async function removePhoto(kind, item, photo, signal) {
  const cache = currentListCache();
  const same = (entry) => String(entry.id) === String(photo);
  try {
    await (kind === "lost" ? L.deleteLostPhoto : E.deleteErrandPhoto)(item.id, photo);
    return item.photos.filter((entry) => !same(entry));
  } catch (error) {
    // A previous DELETE may have succeeded without a response. A 404 alone
    // doesn't tell us whether the photo, or the whole record, is missing.
    if (error.status !== 404 || signal.aborted || currentListCache() !== cache) throw error;
    const fresh = await detail[kind](item.id, undefined, signal);
    if (!Array.isArray(fresh.photos) || fresh.photos.some(same)) throw error;
    cache.invalidate(kind);
    return fresh.photos;
  }
}
function Preview({ file }) {
  const [url, set] = useState("");
  useEffect(() => {
    const u = URL.createObjectURL(file);
    set(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  return url && <img src={url} alt={file.name} />;
}
function Editor({ kind, item }) {
  const { announce } = useApp();
  const picker = useRef(null);
  const deleting = useRef(null);
  const recovery = useRef(null);
  const [title, setTitle] = useState(item?.title || ""),
    [content, setBody] = useState(item?.body || item?.content || ""),
    [loc, setLoc] = useState(item?.location || ""),
    [type, setType] = useState(item?.type || "LOST"),
    [photos, setPhotos] = useState([]),
    [photoTarget, setPhotoTarget] = useState(null),
    [old, setOld] = useState(item),
    [uncertain, block] = useState(false),
    [saved, setSaved] = useState(null),
    [pending, setPending] = useState([]),
    [ctx, setCtx] = useState(""),
    [submitting, setSubmitting] = useState(false),
    draft = useRequestScope(),
    locationRequest = useRequestScope(),
    submission = useRequestScope(),
    photoTask = useTask(),
    upload = useTask(),
    idRef = useRef(null);
  const locked = !!saved || uncertain || submitting || photoTask.busy;
  useLayoutEffect(() => {
    if (locked || !deleting.current) return;
    const button = deleting.current;
    deleting.current = null;
    if (document.activeElement === document.body)
      (button.isConnected ? button : picker.current)?.focus();
  }, [locked, old]);
  useLayoutEffect(() => {
    if (submitting || !(uncertain || upload.error)) return;
    const result = recovery.current;
    if (document.activeElement === document.body || result?.contains(document.activeElement)) {
      result?.scrollIntoView({ block: "nearest" });
    }
  }, [submitting, uncertain, upload.error]);
  const editingPost = kind === "community" && !!item;
  const category = useData(
    async (s) => {
      if (kind === "lost") {
        const categories = await L.getLostCategories(undefined, s);
        // A retired category must not silently fall through to the first option.
        if (item && !categories.some((c) => c.id === item.categoryId))
          return [{ id: item.categoryId, name: "기존 분류 " + item.categoryId }, ...categories];
        if (!categories.length) throw Error("등록할 분류가 없어요. 잠시 후 다시 시도해주세요.");
        return categories;
      }
      if (kind === "errands") return [{ id: item?.categoryId ?? 1, name: "심부름" }];
      if (editingPost) return [{ id: item.categoryId, name: item.category }];
      const posts = await C.listPosts(undefined, s, { page: 0, size: 50 });
      return Array.from(
        new Map([
          [4, "카테고리 4"],
          [1, "카테고리 1"],
          [2, "카테고리 2"],
          ...posts.map((p) => [p.categoryId, p.category]),
        ]),
        ([id, name]) => ({ id, name }),
      );
    },
    [kind, item],
  );
  const back = "/" + kind + (item ? "/" + item.id : "");
  const attach = async (id, list, view) => {
    for (let i = 0; i < list.length; i++) {
      const a = list[i];
      try {
        if (kind === "lost") await L.uploadLostPhoto(id, a, a.key);
        else await E.uploadErrandPhoto(id, a, { requestId: a.key });
      } catch (e) {
        setPending(list.slice(i));
        throw Error(
          "글은 저장됐어요. 남은 사진만 다시 첨부해 주세요. " + e.message,
        );
      }
    }
    if (!view.aborted) go("/" + kind + "/" + id);
  };
  const save = async (d) => {
    if (locked || idRef.current) return;
    const view = submission.start();
    const cache = currentListCache();
    draft.cancel();
    locationRequest.cancel();
    const body = {
      ...d,
      type,
      location: loc,
      title,
      content,
      categoryId: Number(d.categoryId),
      price: Number(d.price || 0),
    };
    // The time control displays minutes, but an existing record may include seconds.
    if (kind === "lost" && d.occurredTime && d.occurredTime === item?.occurredTime?.slice(0, 5))
      body.occurredTime = item.occurredTime;
    let r;
    try {
      r =
        kind === "community"
          ? item
            ? await C.updatePost(item.id, title, content)
            : photos.length
              ? await C.createPostWithPhotos(
                  title,
                  content,
                  undefined,
                  body.categoryId,
                  photos,
                )
              : await C.createPost(title, content, undefined, body.categoryId)
          : kind === "lost"
            ? item
              ? await L.updateLostItem(item.id, body)
              : await L.createLostItem(body)
            : item
              ? await E.updateErrand(item.id, body)
              : await E.createErrand(body);
    } catch (e) {
      if (!item && C.isUncertainCreate(e)) {
        cache.invalidate(kind);
        block(true);
        throw Error(C.UNCERTAIN_CREATE_MESSAGE);
      }
      throw e;
    }
    // A patch can return no body. When a record is returned, confirm it
    // before starting any photo uploads or leaving the editor.
    if (item && r?.id != null && String(r.id) !== String(item.id))
      throw Error("수정한 글의 번호가 일치하지 않아요. 최신 내용을 확인해주세요.");
    const id =
      item?.id ||
      r?.id ||
      (kind === "errands" && /^[1-9]\d*$/.test(String(r)) ? String(r) : null);
    if (!id) {
      cache.invalidate(kind);
      block(true);
      throw Error(C.UNCERTAIN_CREATE_MESSAGE);
    }
    idRef.current = id;
    setSaved(id);
    // Initial and retried uploads share one status, separate from the saved post.
    if (kind !== "community" && photos.length) await upload.run(() => attach(id, photos, view));
    else if (!view.aborted) go("/" + kind + "/" + id);
  };
  return (
    <>
      <Title title={names[kind] + (item ? " 수정" : " 글쓰기")} back={back} />
      <div className="panel editor posteditor" onChangeCapture={draft.cancel}>
        {old && (
          <Gallery
            kind={kind}
            item={old}
            disabled={locked}
            feedbackFor={(id) => photoTarget === id && <Feedback task={photoTask} reveal />}
            remove={
              kind === "community"
                ? undefined
                : (photo, button) => photoTask.run(async () => {
                    setPhotoTarget(photo);
                    if (button === document.activeElement) deleting.current = button;
                    const photos = await removePhoto(kind, old, photo, submission.start());
                    setOld((current) => ({ ...current, photos }));
                  })
            }
          />
        )}
        {editingPost ? (
          <p>등록한 게시글의 카테고리와 사진은 수정할 수 없어요.</p>
        ) : (
          <>
            <FilePick
              inputRef={picker}
              describedBy="post-photo-count"
              disabled={locked}
              onFiles={(files) =>
                photoTask.run(async () => {
                  setPhotoTarget(null);
                  if (files.length + photos.length + (old?.photos?.length || 0) > 5)
                    throw Error("사진은 최대 5장입니다.");
                  if (kind === "community")
                    C.validateCommunityPhotos([...photos, ...files.map((file) => ({ file, uri: file.name }))]);
                  const next = [...photos];
                  for (const file of files) next.push({ ...(await asset(file)), key: uuid() });
                  setPhotos(next);
                })
              }
            />
            <small id="post-photo-count" className="photocount" aria-live="polite" aria-atomic="true">
              {photos.length + (old?.photos?.length || 0)} / 5장
            </small>
            {photoTarget === null && <Feedback task={photoTask} reveal />}
            <div className="previews">
              {photos.map((a, i) => (
                <div key={a.key}>
                  <Preview file={a.file} />
                  <button
                    disabled={locked}
                    onClick={() => {
                      draft.cancel();
                      if (photoTarget === null) photoTask.setError("");
                      setPhotos(photos.filter((_, j) => i !== j));
                      picker.current?.focus();
                    }}
                  >
                    {i + 1}번 삭제
                  </button>
                </div>
              ))}
            </div>
          </>
        )}
        {photos.length > 0 && !saved && !uncertain && (
          <Extras title="사진으로 AI 초안 작성">
            <label className="field">
              추가 설명
              <input
                value={ctx}
                disabled={locked}
                onChange={(e) => setCtx(e.target.value)}
                maxLength={1000}
              />
            </label>
            <Action
              disabled={locked}
              pendingText="AI 초안을 만들고 있어요. 입력 내용을 바꾸면 요청이 취소됩니다."
              ask={
                title || content
                  ? "작성한 제목과 본문을 초안으로 바꿀까요?"
                  : null
              }
              fn={async () => {
                const signal = draft.start();
                try {
                  const d = await AI.generatePostDraft(
                    photos[0],
                    kind === "lost" ? type : kind === "errands" ? "ERRAND" : "COMMUNITY",
                    ctx,
                    undefined,
                    signal,
                  );
                  if (signal.aborted) return;
                  setTitle(d.title);
                  setBody(d.content);
                  announce("AI 초안을 제목과 내용에 넣었어요.");
                } catch (error) {
                  if (!signal.aborted) throw Error(AI.draftErrorMessage(error));
                }
              }}
            >
              첫 사진으로 초안 만들기
            </Action>
          </Extras>
        )}
        <Result state={category}>
          {(cats) => (
            <Form
              disabled={locked}
              onSave={async (data) => {
                setSubmitting(true);
                try {
                  await save(data);
                } finally {
                  setSubmitting(false);
                }
              }}
              label={item ? "수정 저장" : "게시글 등록"}
            >
              <Field
                label="카테고리"
                name="categoryId"
                disabled={editingPost}
                value={item?.categoryId}
                options={cats.map((x) => [x.id, x.name])}
              />
              {kind === "lost" && (
                <label className="field">
                  유형
                  <select
                    value={type}
                    onChange={(e) => setType(e.target.value)}
                  >
                    <option value="LOST">분실물</option>
                    <option value="FOUND">습득물</option>
                  </select>
                </label>
              )}
              <label className="field">
                제목
                <input
                  placeholder="제목을 입력해주세요."
                  value={title}
                  maxLength={100}
                  required
                  onChange={(e) => setTitle(e.target.value)}
                />
              </label>
              <label className="field">
                내용
                <textarea
                  placeholder="자세한 내용을 입력해주세요."
                  value={content}
                  required
                  rows={6}
                  maxLength={10000}
                  onChange={(e) => setBody(e.target.value)}
                />
              </label>
              {kind !== "community" && (
                <>
                  <label className="field">
                    장소
                    <input
                      value={loc}
                      required={kind === "lost"}
                      maxLength={255}
                      onChange={(e) => {
                        locationRequest.cancel();
                        setLoc(e.target.value);
                      }}
                    />
                  </label>
                  <Action
                    fn={() =>
                      new Promise((resolve, reject) => {
                        const signal = locationRequest.start();
                        navigator.geolocation.getCurrentPosition(
                          (p) => {
                            if (signal.aborted) return resolve();
                            setLoc(
                              "위도 " +
                                p.coords.latitude.toFixed(3) +
                                ", 경도 " +
                                p.coords.longitude.toFixed(3),
                            );
                            resolve();
                          },
                          () => signal.aborted
                            ? resolve()
                            : reject(Error("위치를 확인할 수 없습니다. 직접 입력해주세요.")),
                          { timeout: 10000 },
                        );
                      })
                    }
                  >
                    현재 위치 사용
                  </Action>
                </>
              )}
              {kind === "errands" && (
                <Field
                  type="number"
                  name="price"
                  label="보상 포인트"
                  min="0"
                  max="2147483647"
                  value={item?.price ?? 0}
                />
              )}
              {kind === "lost" && (
                <>
                  <Field
                    type="date"
                    name="occurredDate"
                    label="날짜"
                    value={item?.occurredDate}
                  />
                  <Field
                    type="time"
                    name="occurredTime"
                    label="시간 (선택)"
                    optional
                    value={item?.occurredTime?.slice(0, 5)}
                  />
                  <Field
                    name="characteristics"
                    label="특징 (선택)"
                    optional
                    value={item?.characteristics}
                    maxLength={1000}
                  />
                </>
              )}
            </Form>
          )}
        </Result>
        {(uncertain || saved) && (
          <div ref={recovery}>
            <Feedback task={upload} />
            {upload.busy && <p role="status">글을 저장했어요. 사진을 첨부하고 있어요.</p>}
            <div className="actions">
              {saved && pending.length > 0 && (
                <button
                  type="button"
                  disabled={upload.busy}
                  onClick={() => upload.run(() => attach(saved, pending, submission.start()))}
                >
                  남은 사진 {pending.length}장 다시 첨부
                </button>
              )}
              <Link className="button" to={saved ? "/" + kind + "/" + saved : "/" + kind}>
                저장 결과 확인
              </Link>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
