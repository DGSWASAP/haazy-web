import { useEffect, useRef } from "react";
import { Me } from "../data";
import { useApp, useData } from "./common";

// One handoff per signed-in layout. Never put profiles into history or storage.
// The account screen can still be downloading when the article unmounts.
export function useProfileHandoff(route) {
  const handoff = useRef(null);
  useEffect(() => {
    const read = handoff.current;
    if (!read) return;
    if (route !== read.route) {
      read.controller.abort();
      handoff.current = null;
      return;
    }
    return () => {
      read.controller.abort();
      if (handoff.current === read) handoff.current = null;
    };
  }, [route]);
  return handoff;
}

const readProfile = (id, page, signal) => Me.getPublicProfile(id, { page, size: 20 }, undefined, signal);

export function useAuthorProfile(id, enabled) {
  const { profileHandoff } = useApp();
  const pending = useRef(null);
  const state = useData(signal => {
    signal.throwIfAborted();
    const controller = new AbortController();
    const read = { route: "/members/" + id, controller, promise: readProfile(id, 0, controller.signal) };
    pending.current = read;
    signal.addEventListener("abort", () => {
      if (profileHandoff.current !== read) controller.abort();
    }, { once: true });
    return read.promise;
  }, [id], { enabled });
  function onNavigate() {
    if (enabled && state.busy && !state.error && pending.current && !pending.current.controller.signal.aborted)
      profileHandoff.current = pending.current;
  }
  return { ...state, onNavigate };
}

export function useMemberProfile(id, page) {
  const { profileHandoff, route } = useApp();
  return useData(signal => {
    const read = profileHandoff.current;
    if (read && read.route === route && route === "/members/" + id && page === 0 && !read.controller.signal.aborted) {
      profileHandoff.current = null;
      signal.addEventListener("abort", () => read.controller.abort(), { once: true });
      return read.promise;
    }
    return readProfile(id, page, signal);
  }, [page, id]);
}
