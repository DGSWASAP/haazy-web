import React, { useEffect, useId, useRef, useState } from "react";
import { datedMessages } from "../services/chatLabels";
import { getReportChatPhoto, listReportMessages } from "../services/api/admin/reportMessages";
import { Avatar, Link, Pager, useBoardPaging, useData } from "./common";
import "./reportConversation.css";

function Photo({ reportId, messageId, deny }) {
  const [failed, setFailed] = useState(false);
  const image = useRef(null);
  const photo = useData(async (signal) => {
    try {
      return await getReportChatPhoto(reportId, messageId, signal);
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

  if (photo.busy) return <small role="status">사진을 불러오는 중…</small>;
  if (photo.error || failed) return <p role="alert">사진을 확인할 수 없어요.</p>;
  return <img className="report-preview" ref={image} alt="신고 대화의 사진" onError={() => setFailed(true)} />;
}

function Messages({ data, report, deny }) {
  const [photo, setPhoto] = useState(null);
  if (!data.content.length) return <p tabIndex={-1} data-page-item>저장된 대화가 없습니다.</p>;
  return (
    <ol>
      {datedMessages(data.content).map(({ message, divider, time }) => {
        const { id, sender } = message;
        const target = id === report.targetId;
        return (
          <li key={id} data-page-item tabIndex={-1} data-reported={target}>
            {divider && <small>{divider}</small>}
            {target && <strong className="tag">신고된 메시지</strong>}
            <div className="report-sender">
              {sender ? (
                <Link to={"/members/" + sender.id}>
                  <Avatar id={sender.avatarId} />
                  <b>{sender.nickname}</b>
                </Link>
              ) : <span>보낸 사람 정보 없음</span>}
              {time && <time dateTime={message.createdAt}>{time}</time>}
            </div>
            {message.kind === "TEXT" ? (
              <p className="prose">{message.content}</p>
            ) : message.photoAvailable ? (
              <>
                <button type="button" aria-expanded={photo === id}
                  onClick={() => setPhoto(photo === id ? null : id)}>
                  {photo === id ? "사진 닫기" : "사진 보기"}
                </button>
                {photo === id && <Photo reportId={report.id} messageId={id} deny={deny} />}
              </>
            ) : <small>삭제된 사진</small>}
          </li>
        );
      })}
    </ol>
  );
}

function Conversation({ report, deny }) {
  const [page, setPage] = useState(0);
  const state = useData((signal) => listReportMessages(report.id, page, signal), [page]);
  const busy = state.busy || (state.data && state.data.page !== page);
  const [list, turn] = useBoardPaging(page, busy, ({ page }) => setPage(page));
  return (
    <div ref={list}>
      {busy ? (
        <p role="status">대화 기록을 불러오는 중…</p>
      ) : state.error ? (
        <div role="alert">
          <p>신고 대화 기록을 불러올 수 없어요.</p>
          <button type="button" data-page-item onClick={state.reload}>대화 기록 다시 불러오기</button>
        </div>
      ) : (
        <>
          <Messages key={page} data={state.data} report={report} deny={deny} />
          <Pager page={page} more={state.data.hasNext} set={turn} />
        </>
      )}
    </div>
  );
}

export function ReportConversation({ report }) {
  const [open, setOpen] = useState(false);
  const [denied, setDenied] = useState(false);
  const toggle = useRef(null);
  const id = useId();
  function deny() {
    setOpen(false);
    setDenied(true);
    toggle.current?.focus();
  }
  return (
    <section className="report-conversation" aria-label="신고 대화 기록">
      <button type="button" ref={toggle} aria-expanded={open} aria-controls={id}
        onClick={() => { setDenied(false); setOpen(!open); }}>
        {open ? "대화 기록 닫기" : "전체 대화 기록 보기"}
      </button>
      {denied && <p role="alert">대화 기록을 볼 권한을 확인해 주세요.</p>}
      <div id={id} hidden={!open}>
        {open && <Conversation report={report} deny={deny} />}
      </div>
    </section>
  );
}
