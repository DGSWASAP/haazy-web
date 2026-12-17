import React, { useLayoutEffect, useSyncExternalStore } from "react";
import { UserRound } from "lucide-react";
import { isWithdrawnAuthor, rememberWithdrawal, subscribe } from "../services/withdrawnAuthors";

export function useWithdrawnAuthor(item) {
  const withdrawn = useSyncExternalStore(subscribe, () => isWithdrawnAuthor(item));
  useLayoutEffect(() => rememberWithdrawal(item), [item]);
  return withdrawn;
}

export function WithdrawnAuthor({ detail = false }) {
  return (
    <span className={detail ? "post-author withdrawn-author" : "withdrawn-author"}>
      <span className="avatar" aria-hidden="true"><UserRound size={detail ? 19 : 14} /></span>
      <strong>탈퇴한 회원</strong>
    </span>
  );
}

export function ListAuthor({ item, children }) {
  return useWithdrawnAuthor(item) ? <WithdrawnAuthor /> : children ?? null;
}
