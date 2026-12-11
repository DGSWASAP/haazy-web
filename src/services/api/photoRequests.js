import { subscribeSession } from "../session.js";

const photoPath = /^\/(?:api\/errands|community\/posts|lost\/items)\/[1-9]\d*\/photos\/[1-9]\d*$/;
const photoParent = /^\/(?:api\/errands|community\/posts|lost\/items)\/[1-9]\d*(?=\/|$)/;
const pending = new Map();

export function isShareablePhotoRead(path, options) {
  return photoPath.test(path) &&
    options.responseType === "blob" &&
    (options.method === undefined || options.method === "GET") &&
    Object.keys(options).every(key => ["method", "responseType", "signal"].includes(key));
}

export function forgetChangedPhotoReads(path, method) {
  if (!["POST", "PUT", "PATCH", "DELETE"].includes(method)) return;
  const parent = path.match(photoParent)?.[0];
  if (!parent) return;
  // A new reader after a write must start a new read. Existing readers keep
  // their own request and cancellation lifecycle.
  for (const path of pending.keys()) {
    if (path.startsWith(parent + "/photos/")) pending.delete(path);
  }
}

function forget(path, entry) {
  if (pending.get(path) === entry) pending.delete(path);
}

function abortReason(signal) {
  return signal.reason ?? new DOMException("The operation was aborted.", "AbortError");
}

export function sharePhotoRead(path, session, signal, load) {
  if (signal?.aborted) return Promise.reject(abortReason(signal));
  let entry = pending.get(path);
  if (entry?.revision !== session.revision || entry?.token !== session.accessToken) {
    const controller = new AbortController();
    const current = {
      controller,
      revision: session.revision,
      token: session.accessToken,
      readers: 0,
      settled: false,
    };
    entry = current;
    pending.set(path, current);
    const unsubscribe = subscribeSession(() => {
      forget(path, current);
      controller.abort();
    });
    current.response = Promise.resolve().then(() => {
      if (controller.signal.aborted) throw abortReason(controller.signal);
      return load(controller.signal);
    }).then(value => {
      if (controller.signal.aborted) throw abortReason(controller.signal);
      return value;
    }).finally(() => {
      current.settled = true;
      forget(path, current);
      unsubscribe();
    });
  }

  entry.readers++;
  return new Promise((resolve, reject) => {
    const finish = () => {
      signal?.removeEventListener("abort", abort);
      if (--entry.readers === 0 && !entry.settled) {
        forget(path, entry);
        entry.controller.abort();
      }
    };
    const abort = () => {
      finish();
      reject(abortReason(signal));
    };
    signal?.addEventListener("abort", abort, { once: true });
    entry.response.then(
      value => {
        if (signal?.aborted) return;
        finish();
        resolve(value);
      },
      error => {
        if (signal?.aborted) return;
        finish();
        reject(error);
      },
    );
  });
}
