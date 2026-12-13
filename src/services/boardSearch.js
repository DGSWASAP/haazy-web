import { listErrands } from "./api/errand/errandApi";

export function matchesBoardText(item, query) {
  const term = query.trim().toLowerCase();
  return !term || [item.title, item.body, item.content, item.location, item.name].some(
    (text) => typeof text === "string" && text.toLowerCase().includes(term),
  );
}

// Changing the query releases its list subscription and cancels this short delay.
export async function readErrandPage(page, size, keyword, signal) {
  if (page === 0 && keyword) {
    await new Promise((resolve) => {
      const timer = setTimeout(finish, 200);
      function finish() {
        clearTimeout(timer);
        signal.removeEventListener("abort", finish);
        resolve();
      }
      signal.addEventListener("abort", finish, { once: true });
    });
    signal.throwIfAborted();
  }
  return listErrands({ page, size, keyword }, undefined, signal);
}
