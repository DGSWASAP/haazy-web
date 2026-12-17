import { optionalId } from "./api/id.js";
import { subscribeSession } from "./session.js";

// List pages and detail reads can arrive in either order. Keep only confirmed
// IDs for this login, so an older list cannot restore a name or photo.
const withdrawn = new Set();
const listeners = new Set();
export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
subscribeSession(() => {
  withdrawn.clear();
  for (const listener of listeners) listener();
});

export function isWithdrawnAuthor(item) {
  return item.authorWithdrawn === true || withdrawn.has(optionalId(item.requesterId ?? item.authorId));
}

export function rememberWithdrawal(item) {
  const id = optionalId(item.requesterId ?? item.authorId);
  if (item.authorWithdrawn !== true || !id || withdrawn.has(id)) return;
  withdrawn.add(id);
  for (const listener of listeners) listener();
}
