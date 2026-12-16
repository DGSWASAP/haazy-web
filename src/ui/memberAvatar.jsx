import React from "react";
import { UserRound } from "lucide-react";
import { roomInitial } from "../services/chatLabels";
import { Avatar } from "./common";

export const MemberAvatar = React.memo(function MemberAvatar({ id, label, avatarId, large = false }) {
  // Use just the last digits for colour so even long IDs stay exact.
  const tone = id ? Number(id.slice(-2)) % 5 : null;
  return (
    <span className="sender-avatar" data-tone={tone}>
      <Avatar id={avatarId} large={large}
        fallback={id && label ? roomInitial(label) : <UserRound size={20} />} />
    </span>
  );
});
