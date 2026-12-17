import React, { useEffect, useState } from "react";
import { clearChats, offlineRooms, storageFailed } from "../services/chatStorage";
import { getSession } from "../services/session";
import { Link } from "./common";
import "./offlineChats.css";

export function ClearChats({ sessionId }) {
  const [status, setStatus] = useState("");
  const [failed, setFailed] = useState(storageFailed);
  useEffect(() => {
    const update = () => setFailed(storageFailed());
    window.addEventListener("chat-storage", update);
    return () => window.removeEventListener("chat-storage", update);
  }, []);
  return (
    <div className="chat-storage">
      <details>
        <summary>이 기기의 오프라인 저장</summary>
        <p>최대 20개 방의 최근 메시지 50개씩을 조회 후 7일간 보관해요.
          다른 기기로 동기화되지 않아요. 지우면 다음 로그인이나 온라인 재접속 전까지 저장을 멈춰요.</p>
        <button onClick={() => setStatus(clearChats(sessionId)
          ? "저장한 채팅을 지웠어요." : "저장한 채팅을 지울 수 없어요. 브라우저 사이트 데이터를 확인해 주세요.")}>
          저장한 채팅 지우기
        </button>
        <p role="status">{status}</p>
      </details>
      {failed && <p role="alert">오프라인 저장을 사용할 수 없어요. 브라우저 저장 공간과 설정을 확인해 주세요.</p>}
    </div>
  );
}

export function OfflineChats({ sessionId, route, retry, logout }) {
  const [rooms, setRooms] = useState(() => offlineRooms(sessionId));
  useEffect(() => {
    function update() {
      setRooms(getSession() ? offlineRooms(sessionId) : []);
    }
    update();
    const timer = setInterval(update, 30000);
    const events = ["storage", "chat-storage", "pageshow", "focus"];
    for (const name of events) window.addEventListener(name, update);
    return () => {
      clearInterval(timer);
      for (const name of events) window.removeEventListener(name, update);
    };
  }, [sessionId]);
  const id = /^\/chats\/(\d+)$/.exec(route.split("?")[0])?.[1];
  const room = rooms.find(item => item.id === id);
  return (
    <main className="offline-chats">
      <header>
        <strong role="status">오프라인 · 읽기 전용</strong>
        <p>저장한 채팅만 표시해요. 전송·삭제·신고와 읽음 처리는 할 수 없어요.</p>
        <button className="primary" onClick={retry}>다시 연결</button>
        <button onClick={logout}>로그아웃</button>
      </header>
      {id && <Link to="/chats">← 저장한 대화방 목록</Link>}
      <h1>{room?.name || (id ? "채팅방" : "저장한 대화방")}</h1>
      {!id && !rooms.length && <p>이 기기에 저장한 대화방이 없어요.</p>}
      {!id && rooms.map(item => (
        <Link key={item.id} to={"/chats/" + item.id}>{item.name} ›</Link>
      ))}
      {id && !room?.messages?.length && <p>이 방에 저장된 메시지가 없어요.</p>}
      {room?.saved && <small>마지막 저장 {new Date(room.saved).toLocaleString("ko-KR")}</small>}
      {room?.messages?.map(message => (
        <article key={message.id}>
          <strong>{message.sender || "참여자"}</strong>
          <p>{message.photo ? "사진은 온라인에서 볼 수 있어요." :
            message.deleted ? "삭제된 메시지" : message.text || "온라인에서 확인해 주세요."}</p>
        </article>
      ))}
      <ClearChats sessionId={sessionId} />
    </main>
  );
}
