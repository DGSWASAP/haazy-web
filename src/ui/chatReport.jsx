import React from "react";
import { Flag } from "lucide-react";
import { go, Link } from "./common";

// Both entry points identify the same message, never the room or the sender.
export function ChatReport({ id, sender, closeMenu }) {
  const to = "/me/report?type=CHAT_MESSAGE&id=" + id;
  const description = "message-" + id;
  if (closeMenu) {
    return (
      <button role="menuitem" type="button" tabIndex={-1} aria-describedby={description}
        onClick={() => {
          closeMenu(false);
          go(to, false, true);
        }}>
        <Flag size={17} aria-hidden="true" /> 메시지 신고
      </button>
    );
  }
  return (
    <Link to={to} aria-label={sender.id ? sender.label + "님의 메시지 신고" : "메시지 신고"}
      aria-describedby={description}>
      신고
    </Link>
  );
}
