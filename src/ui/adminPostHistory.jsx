import React, { useEffect, useRef, useState } from "react";
import { readPostHistory, readReviewPhoto } from "../services/api/admin/postHistoryApi";
import { Empty, Link, Pager, Result, Title, useBoardPaging, useBoardView, useData } from "./common";
import "./adminPostHistory.css";

const koreanTime = new Intl.DateTimeFormat("ko-KR", {
  dateStyle: "long", timeStyle: "short", timeZone: "Asia/Seoul",
});

function Photo({ postId, photoId, label, deny }) {
  const image = useRef(null);
  const [failed, setFailed] = useState(false);
  const photo = useData(async (signal) => {
    try {
      return await readReviewPhoto(postId, photoId, signal);
    } catch (error) {
      if (!signal.aborted && error.status === 403) deny();
      throw error;
    }
  });
  useEffect(() => {
    if (!photo.data || !image.current) return;
    const url = URL.createObjectURL(photo.data);
    image.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [photo.data, failed]);
  if (photo.busy) return <p role="status">사진을 불러오는 중…</p>;
  if (photo.error || failed) return <p role="alert">검토용 사진을 확인하지 못했어요.</p>;
  return <img ref={image} alt={label} onError={() => setFailed(true)} />;
}

function Post({ post, postId, deny }) {
  const [photo, setPhoto] = useState(null);
  if (!post) return <p role="status">게시글 원문을 찾을 수 없어요.</p>;
  return (
    <article className="panel review-post">
      <span className="tag">{post.hidden ? "숨김 상태" : "공개 상태"}</span>
      <h2>{post.title}</h2>
      <p className="prose">{post.content}</p>
      {post.photoIds.map((id, index) => {
        const label = "검토용 사진 " + (index + 1);
        return (
          <div key={id}>
            <button aria-expanded={photo === id} onClick={() => setPhoto(photo === id ? null : id)}>
              {label} {photo === id ? "닫기" : "보기"}
            </button>
            {photo === id && <Photo postId={postId} photoId={id} label={label} deny={deny} />}
          </div>
        );
      })}
    </article>
  );
}

function Record({ item, detail }) {
  return (
    <article className="review-action" data-page-item tabIndex={-1}>
      <h3>게시글 #{item.postId} · {item.restoredAt ? "복구됨" : "숨김 조치"}</h3>
      <strong>적용 기준 · {item.rule}</strong>
      <p className="prose">{item.reason}</p>
      <small>조치자 #{item.hiddenBy} · <time dateTime={item.createdAt}>
        {koreanTime.format(new Date(item.createdAt))}
      </time></small>
      {item.restoredAt && (
        <>
          <p className="prose">복구 사유 · {item.restoreReason}</p>
          <small>복구자 #{item.restoredBy} · <time dateTime={item.restoredAt}>
            {koreanTime.format(new Date(item.restoredAt))}
          </time></small>
        </>
      )}
      {!detail && (
        <Link className="button" to={"/admin/post-history/" + item.postId}
          aria-label={"게시글 #" + item.postId + " 검토"}>게시글 검토</Link>
      )}
    </article>
  );
}

function History({ postId, deny }) {
  const [{ page }, update] = useBoardView({ page: 0 });
  const state = useData((signal) => readPostHistory(postId, page, signal), [postId, page]);
  const loading = state.busy || !!(state.data && state.data.page !== page);
  const [list, turn] = useBoardPaging(page, loading, update);
  return (
    <Result state={loading ? { busy: true } : state}>
      {(data) => (
        <>
          {postId && <Post post={data.post} postId={postId} deny={deny} />}
          <div className="panel review-history" ref={list}>
            <h2>{postId ? "이 글의 조치 내역" : "전체 조치 내역"}</h2>
            {data.content.map(item => <Record key={item.id} item={item} detail={!!postId} />)}
            {!data.content.length && <Empty>게시글 조치 내역이 없어요.</Empty>}
            <Pager page={page} set={turn} more={data.more} />
          </div>
        </>
      )}
    </Result>
  );
}

export default function AdminPostHistory({ postId }) {
  const [denied, setDenied] = useState(false);
  const source = history.state?.fromDetail;
  const back = /^\/admin\/reports\/\d+$/.test(source) ? source : "/admin/post-history";
  return (
    <>
      <Title title={postId ? "게시글 검토" : "게시글 조치 내역"} back={postId ? back : "/admin"} />
      {denied ? (
        <div className="state" role="alert">
          검토 권한을 다시 확인해주세요.
          <button onClick={() => setDenied(false)}>다시 확인</button>
        </div>
      ) : <History postId={postId} deny={() => setDenied(true)} />}
    </>
  );
}
