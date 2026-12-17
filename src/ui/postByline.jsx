import React from "react";
import { useWithdrawnAuthor, WithdrawnAuthor } from "./withdrawnAuthor";
import { RotateCw, UserRound } from "lucide-react";
import { AVATAR_PRESETS } from "../constants/profile";
import { isTemporaryReadError } from "../services/listCache";
import { Avatar, Link, date, useApp } from "./common";
import { useAuthorProfile } from "./authorProfile";

const text = value => typeof value === "string" ? value.trim() : "";

export function PostByline({ id, kind, item, badge }) {
  const { user } = useApp();
  const errand = kind === "errands";
  const nickname = text(errand ? item.requesterNickname : item.authorNickname);
  const preset = errand ? item.requesterAvatarId : item.authorAvatarId;
  const avatar = AVATAR_PRESETS.find(entry => entry.id === preset);
  const own = id === user.id;
  const withdrawn = useWithdrawnAuthor(item);
  const lookup = !withdrawn && !!id && !own && (!nickname || !avatar);
  const profile = useAuthorProfile(id, lookup);
  const busy = lookup && profile.busy;
  const error = lookup && profile.error;
  const denied = [401, 403, 404, 410].includes(error?.status);
  const member = own ? user : lookup && profile.data?.id === id ? profile.data : null;
  const name = denied ? "" : nickname || text(member?.nickname);
  const avatarId = denied ? null : avatar?.id ?? member?.avatarId;
  const author = <>
    <Avatar id={avatarId} fallback={avatarId ? null : <UserRound size={19} />} />
    <strong>{name || (busy ? "작성자 확인 중…" : "작성자 정보 없음")}</strong>
  </>;
  return (
    <div className="meta">
      {withdrawn ? <WithdrawnAuthor detail /> : id && !denied ? (
        <Link className="post-author" to={"/members/" + id} onNavigate={profile.onNavigate}
          aria-busy={busy} aria-label={name ? name + "님 프로필 보기" : "작성자 프로필 보기"}>
          {author}
        </Link>
      ) : <span className="post-author">{author}</span>}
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
