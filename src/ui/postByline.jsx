import React from "react";
import { RotateCw } from "lucide-react";
import { Me } from "../data";
import { positiveId } from "../services/api/id";
import { isTemporaryReadError } from "../services/listCache";
import { Avatar, Link, date, useApp, useData } from "./common";
import { MemberAvatar } from "./memberAvatar";

const text = (value) => typeof value === "string" ? value.trim() : "";

function authorId(value) {
  if (value == null) return null;
  try {
    return positiveId(value);
  } catch {
    return null;
  }
}

export function PostByline({ kind, item, badge }) {
  const { user } = useApp();
  const errand = kind === "errands";
  const id = authorId(errand ? item.requesterId : item.authorId);
  const nickname = text(errand ? item.requesterNickname : item.authorNickname);
  const avatarId = text(errand ? item.requesterAvatarId : item.authorAvatarId);
  const own = id === user.id;
  const lookup = Boolean(id && !own && (!nickname || !avatarId));
  const profile = useData(
    (signal) => Me.getPublicProfile(id, { size: 1 }, undefined, signal),
    [id],
    { enabled: lookup },
  );
  const member = own ? user : lookup && profile.data?.id === id ? profile.data : null;
  const loading = lookup && profile.busy;
  const error = lookup && profile.error;
  const canOpen = id && ![403, 404, 410].includes(error?.status);
  const official = kind === "notices" && !id && !nickname;
  const name = text(member?.nickname) || nickname;
  const author = (
    <>
      {official ? <Avatar /> : <MemberAvatar id={id} label={name} avatarId={member?.avatarId || avatarId} />}
      <strong>{name || (official ? "Haazy 운영진" : loading ? "작성자 확인 중…" : "작성자 정보 없음")}</strong>
    </>
  );
  return (
    <div className="meta post-byline">
      {canOpen ? (
        <Link className="post-author" to={"/members/" + id} aria-busy={loading}
          aria-label={name ? name + "님 프로필 보기" : "작성자 프로필 보기"}>
          {author}
        </Link>
      ) : (
        <span className="post-author">{author}</span>
      )}
      {error && isTemporaryReadError(error) && (
        <button type="button" className="iconbtn" aria-label="작성자 다시 불러오기" onClick={profile.reload}>
          <RotateCw size={16} />
        </button>
      )}
      {badge && <span className="tag">{badge}</span>}
      <span>{item.time || date(item.createdAt)}</span>
    </div>
  );
}
