import { subscribeSession } from "./session.js";

const loading = Object.freeze({ busy: true });
const freshMs = 3000;
const capacity = 32;
export const isTemporaryReadError = (error) =>
  [0, 408, 429].includes(error.status) || error.status >= 500;
export const listKey = (domain, parameters) => JSON.stringify([domain, ...parameters]);

// One store per login. Only explicitly opted-in list projections enter this map.
export class ListCache {
  entries = new Map();
  disposed = false;

  snapshot(key) {
    return this.entries.get(key)?.state ?? loading;
  }

  prepare(domain, key, load) {
    if (this.disposed) return () => {};
    const existing = this.entries.get(key);
    // A pending read can already belong to the departing home screen. Keep
    // one subscriber until the next screen mounts, without extending freshness.
    if (existing && (!existing.controller || existing.prepared)) return () => {};
    const hadData = existing && "data" in existing.state;
    const notify = () => {};
    const release = this.watch(domain, key, load, notify);
    const entry = this.entries.get(key);
    if (!entry) return release;
    entry.prepared = notify;
    return () => {
      if (entry.prepared !== notify) return;
      entry.prepared = undefined;
      release();
      if (!hadData && !entry.subscribers.size && this.entries.get(key) === entry) this.entries.delete(key);
    };
  }

  watch(domain, key, load, notify) {
    if (this.disposed) return () => {};
    let entry = this.entries.get(key);
    if (!entry) {
      entry = { domain, state: loading, subscribers: new Map(), updated: 0 };
    }
    // Map insertion order keeps the most recently visited queries at the end.
    this.entries.delete(key);
    this.entries.set(key, entry);
    entry.subscribers.set(notify, load);
    this.trim();
    if (entry.prepared) {
      // The first screen subscriber takes over the in-flight read or its result,
      // including an error that the screen can retry through its normal UI.
      entry.subscribers.delete(entry.prepared);
      entry.prepared = undefined;
    } else if (!entry.updated || performance.now() - entry.updated >= freshMs) {
      this.fetch(entry);
    }
    return () => {
      entry.subscribers.delete(notify);
      if (!entry.subscribers.size) {
        entry.controller?.abort();
        entry.controller = null;
        if (!("data" in entry.state) && this.entries.get(key) === entry) this.entries.delete(key);
        this.trim();
      }
    };
  }

  trim() {
    for (const [key, entry] of this.entries) {
      if (this.entries.size <= capacity) break;
      if (!entry.subscribers.size) this.entries.delete(key);
    }
  }

  publish(entry, state) {
    entry.state = state;
    for (const notify of entry.subscribers.keys()) notify();
  }

  async fetch(entry, manualLoad) {
    if (!entry || this.disposed || entry.controller || !entry.subscribers.size) return;
    const controller = new AbortController();
    entry.controller = controller;
    if (!("data" in entry.state)) this.publish(entry, loading);
    else if (manualLoad || entry.state.refreshError) this.publish(entry, { ...entry.state, refreshing: true });
    try {
      const load = manualLoad ?? entry.subscribers.values().next().value;
      // A page assembled from a cached prefix expires with its oldest source.
      let oldest;
      const reuse = parameters => {
        if (manualLoad) return undefined;
        const source = this.entries.get(listKey(entry.domain, parameters));
        // A reader can extend its own settled prefix. Other queries must
        // still wait for any refresh of their source to finish.
        if (!source?.updated || (source !== entry && source.controller) ||
            performance.now() - source.updated >= freshMs)
          return undefined;
        oldest = Math.min(oldest ?? source.updated, source.updated);
        return source.state.data;
      };
      const data = await load(controller.signal, reuse);
      if (controller.signal.aborted) return;
      entry.updated = oldest ?? performance.now();
      this.publish(entry, { data });
    } catch (error) {
      if (controller.signal.aborted) return;
      entry.updated = 0;
      if (error.status === 401 || error.status === 403) {
        this.invalidate(entry.domain, error);
      } else if ("data" in entry.state && isTemporaryReadError(error)) {
        this.publish(entry, { data: entry.state.data, refreshError: error });
      } else {
        this.publish(entry, { error });
      }
    } finally {
      if (entry.controller === controller) entry.controller = null;
    }
  }

  // A deliberate refresh starts at the current query, even within the freshness window.
  // An older prefix must not replace the fresh result on the next page turn.
  refresh(key, load) {
    const entry = this.entries.get(key);
    if (!entry?.subscribers.size || entry.controller || this.disposed) return;
    for (const [otherKey, other] of this.entries) {
      if (other.domain === entry.domain && !other.subscribers.size) this.entries.delete(otherKey);
    }
    entry.updated = 0;
    return this.fetch(entry, load);
  }

  retry(key) {
    return this.fetch(this.entries.get(key));
  }

  invalidate(domain, denial) {
    const reload = [];
    for (const [key, entry] of this.entries) {
      if (domain && entry.domain !== domain) continue;
      entry.controller?.abort();
      entry.controller = null;
      entry.updated = 0;
      if (entry.subscribers.size === 0) {
        this.entries.delete(key);
      } else {
        this.publish(entry, denial ? { error: denial } : loading);
        if (!denial) reload.push(entry);
      }
    }
    // Invalidate every page before a reload can reuse another page.
    for (const entry of reload) this.fetch(entry);
  }

  dispose() {
    this.disposed = true;
    for (const entry of this.entries.values()) {
      entry.controller?.abort();
      entry.state = loading;
    }
    this.entries.clear();
  }
}

let current = new ListCache();
const listeners = new Set();
export const currentListCache = () => current;
export function watchListSession(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
subscribeSession(() => {
  current.dispose();
  current = new ListCache();
  for (const listener of listeners) listener();
});

// A detail may deny access before the user returns to its still-fresh list.
export function hideDeniedLists(path, error) {
  if (path === "/api/users/me") return current.invalidate(null, error);
  const resources = [
    ["community", /^\/community\/posts(?:\/\d+)?$/],
    ["lost", /^\/lost\/items(?:\/\d+)?$/],
    ["errands", /^\/api\/errands(?:\/\d+)?$/],
    ["notices", /^\/api\/notices(?:\/\d+)?$/],
  ];
  for (const [domain, pattern] of resources) {
    if (pattern.test(path)) return current.invalidate(domain, error);
  }
}

// A successful write invalidates all list shapes in that domain, including
// home and explore. The API caller checks session revision before reaching here.
export function invalidateAfterWrite(path, method) {
  if (!["POST","PUT","PATCH","DELETE"].includes(method)) return;
  if (/^\/community\/posts(?:\/|$)/.test(path)) current.invalidate("community");
  else if (/^\/lost\/items(?:\/|$)/.test(path)) current.invalidate("lost");
  else if (/^\/(?:api\/errands|auth\/admin\/errand-reviews)(?:\/|$)/.test(path)) current.invalidate("errands");
  else if (/^\/api\/admin\/notices(?:\/|$)/.test(path)) current.invalidate("notices");
  else if (/^\/api\/users\/me(?:$|\/blocks\/|\/withdrawal$)|^\/auth\/admin\/users\//.test(path)) current.invalidate();
}
