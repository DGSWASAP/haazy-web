import React, { useEffect, useState } from "react";
import { X } from "lucide-react";
import { Chat, Media } from "../data";
import { SecureImage, asset } from "./photos";
import { uuid } from "./common";
import "./chatAlbum.css";

export async function appendDraftPhotos(current, files) {
  if (current.length + files.length > Chat.CHAT_ALBUM_LIMIT)
    throw new Error("사진은 한 번에 5장까지 보낼 수 있어요.");
  if ([...current.map(image => image.file), ...files].reduce((n, file) => n + file.size, 0) > 5 * 1024 * 1024)
    throw new Error("사진은 합계 5 MiB까지 보낼 수 있어요.");
  const next = [...current];
  // Commit a selection only after every file has decoded successfully.
  for (const file of files) next.push({ ...await asset(file), requestId: uuid() });
  return next;
}

function Thumbnail({ file, index, busy, remove }) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    const value = URL.createObjectURL(file);
    setUrl(value);
    return () => URL.revokeObjectURL(value);
  }, [file]);
  return (
    <button type="button" disabled={busy} aria-label={`${index + 1}번 사진 선택 취소`} onClick={remove}>
      {url && <img src={url} alt="" />}
      <span aria-hidden="true"><X size={12} /></span>
    </button>
  );
}

export function ChatAttachments({ photos, busy, remove }) {
  return (
    <div className="attachment" role="group" aria-label="보낼 사진">
      {photos.map((image, index) =>
        <Thumbnail key={image.requestId} file={image.file} index={index} busy={busy}
          remove={() => remove(image.requestId)} />)}
    </div>
  );
}

export function ChatPhotos({ message }) {
  const items = [message.photo, ...(message.additionalPhotos ?? [])];
  const images = items.map((image, index) =>
    <SecureImage key={message.id + ":" + index}
      load={signal => Media.getChatPhoto(message.chatRoomId, message.id, signal, index + 1)}
      label={items.length === 1 ? "채팅 사진" : `채팅 사진 ${index + 1}/${items.length}`}
      dimensions={Media.hasChatPhotoSize(image) ? image : undefined}
      download />);
  return items.length === 1 ? images[0] : <div className="chat-album">{images}</div>;
}
