import React, { useState, useEffect, useLayoutEffect, useContext, useRef, useCallback, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import {
  ChevronRight,
  ChevronLeft,
  Search,
  Inbox,
  AlertCircle,
  ArrowUpRight,
  ImagePlus,
  X,
} from "lucide-react";
import { AVATAR_PRESETS } from "../constants/profile";
import { currentListCache, isTemporaryReadError, listKey, watchListSession } from "../services/listCache.js";

export const Context = React.createContext(null);
export const useApp = () => useContext(Context);
export function Avatar({ id, large = false, fallback }) {
  const preset = AVATAR_PRESETS.find(item => item.id === id);
  return (
    <span className={large ? "avatar big" : "avatar"} aria-hidden="true">
      {preset?.symbol || fallback || <img src="/brand/logo.webp" alt="" />}
    </span>
  );
}
export function useMediaQuery(query) {
  const [matches, setMatches] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const media = matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, [query]);
  return matches;
}
export function go(path, replace = false, fromLink = false) {
  if (!path.startsWith("/") || path.startsWith("//")) return;
  // Only mark a known list → detail click; a bookmark still returns to its board.
  const board = path.match(/^(\/(?:community|errands|lost|notices))\/\d+$/)?.[1];
  const detailList = path.match(/^(\/chats|\/(?:admin|me)\/(?:reports|inquiries))\/\d+$/)?.[1];
  const fromInbox = !replace && location.pathname === "/inbox" && /^\/(?:notices|errands|chats)\/\d+$/.test(path);
  const fromList = fromLink && !replace && (
    (board && [board, "/", "/explore"].includes(location.pathname)) ||
    (board && board !== "/notices" && /^\/chats\/\d+$/.test(location.pathname)) ||
    (board === "/community" && location.pathname === "/me/posts") ||
    (board === "/errands" && /^\/(?:me\/errands|members\/\d+|admin\/reviews)$/.test(location.pathname)) ||
    detailList === location.pathname
  );
  const origin = fromInbox ? { fromInbox: true } : fromList ? { fromList: true } : {};
  if (fromLink && !replace && path === "/guides" && location.pathname === "/settings") {
    origin.fromSettings = true;
  }
  const nestedDetail = path.startsWith("/me/report?") || /^\/members\/\d+$/.test(path);
  if (fromLink && !replace && nestedDetail &&
      /^\/(?:(?:community|errands|lost|members)\/\d+|chats\/\d+(?:\/members)?)$/.test(location.pathname)) {
    origin.fromDetail = location.pathname;
  }
  history[replace ? "replaceState" : "pushState"](origin, "", path);
  window.dispatchEvent(new CustomEvent("popstate", { detail: { fromLink } }));
}
// A write may finish after the user leaves, even when they have reopened the same URL.
export function usePageNavigation() {
  const { route } = useApp();
  const active = useRef(true);
  useLayoutEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);
  return (path) => {
    if (active.current && route === location.pathname + location.search) go(path);
  };
}
export function Link({ to, children, onNavigate, returnToList, ...other }) {
  return (
    <a
      href={to}
      {...other}
      onClick={(e) => {
        if (
          !e.defaultPrevented &&
          (!e.currentTarget.target || e.currentTarget.target === "_self") &&
          e.button === 0 &&
          !e.ctrlKey &&
          !e.metaKey &&
          !e.shiftKey &&
          !e.altKey
        ) {
          e.preventDefault();
          onNavigate?.();
          const returning = (history.state?.fromInbox && to === "/inbox") ||
            (history.state?.fromSettings && to === "/settings") ||
            history.state?.fromDetail === to ||
            ((history.state?.fromList || history.state?.fromBoard) && location.pathname.startsWith(to + "/"));
          if (returnToList && returning && history.length > 1) {
            history.back();
          } else if (to !== location.pathname + location.search) {
            go(to, false, true);
          }
        }
      }}
    >
      {children}
    </a>
  );
}
export function useData(load, deps = [], { keepOnReload = false, keepOnError = keepOnReload, enabled = true } = {}) {
  const [attempt, retry] = useState(0),
    [state, set] = useState({ busy: true }),
    previous = useRef(null);
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    const c = new AbortController();
    const saved = previous.current;
    const same = keepOnReload && saved && saved.deps.length === deps.length &&
      deps.every((value, i) => Object.is(value, saved.deps[i]));
    if (!same) {
      previous.current = null;
      set({ busy: true });
    } else {
      set((current) => current.refreshError ? { ...current, refreshing: true } : current);
    }
    Promise.resolve()
      .then(() => load(c.signal))
      .then(
        (data) => {
          if (!active) return;
          if (keepOnReload) previous.current = { data, deps };
          set({ data });
        },
        (error) => {
          if (!active) return;
          if (same && keepOnError && isTemporaryReadError(error)) {
            set({ data: saved.data, refreshError: error });
          } else {
            previous.current = null;
            set({ error });
          }
        },
      );
    return () => {
      active = false;
      c.abort();
    };
  }, [...deps, attempt, keepOnReload, keepOnError, enabled]);
  const reload = () => retry((x) => x + 1);
  function refreshWith(data) {
    // A confirmed write is a newer snapshot than the last successful read.
    previous.current = { data, deps };
    set({ data });
    reload();
  }
  return { ...state, reload, refreshWith };
}
// History carries only an opaque id. Search text and pagination stay in this login's memory.
const viewsByLogin = new WeakMap();
export function useBoardView(defaults, slot = "listView", entry = null) {
  const cache = useSyncExternalStore(watchListSession, currentListCache);
  const restore = () => viewsByLogin.get(cache)?.get(history.state?.[slot]) ?? defaults;
  const [local, setView] = useState(restore);
  // The chat rail stays mounted across several history entries. New entries
  // inherit its current view, while back/forward restores each entry's own view.
  const view = entry !== null && history.state?.[slot] ? restore() : local;
  useLayoutEffect(() => {
    if (entry === null) return;
    if (history.state?.[slot]) setView(view);
    else update({});
  }, [cache, slot, entry]);
  function update(patch) {
    const next = { ...view, ...patch };
    const id = history.state?.[slot] ?? crypto.randomUUID();
    if (!history.state?.[slot]) history.replaceState({ ...history.state, [slot]: id }, "");
    let views = viewsByLogin.get(cache);
    if (!views) viewsByLogin.set(cache, views = new Map());
    views.delete(id);
    views.set(id, next);
    if (views.size > 32) views.delete(views.keys().next().value);
    setView(next);
  }
  return [view, update];
}
// The pager can disappear while loading, or stay at the bottom on a cache hit.
export function useBoardPaging(page, busy, update) {
  const list = useRef(null);
  const origin = useRef(null);
  useLayoutEffect(() => {
    if (!origin.current || busy) return;
    const previous = origin.current;
    origin.current = null;
    // Do not interrupt someone who moved to the search box while waiting.
    if (document.activeElement !== document.body && document.activeElement !== previous) return;
    const first = list.current?.querySelector("a[href], [data-page-item]");
    first?.focus({ preventScroll: true });
    first?.scrollIntoView({ block: "nearest" });
  }, [page, busy]);
  function turn(nextPage) {
    origin.current = document.activeElement;
    update({ page: nextPage });
  }
  return [list, turn];
}
// Identity includes every server query parameter and the shape returned by load.
export function useListData(domain, parameters, load) {
  const cache = useSyncExternalStore(watchListSession, currentListCache);
  const key = listKey(domain, parameters);
  const subscribe = useCallback(notify => cache.watch(domain, key, load, notify), [cache, domain, key]);
  const state = useSyncExternalStore(subscribe, () => cache.snapshot(key));
  return { ...state, reload: () => cache.retry(key) };
}
export function Result({ state, children, refreshMessage = "최신 목록을 불러오지 못했어요." }) {
  if (state.busy)
    return (
      <div className="state" role="status">
        불러오는 중…
      </div>
    );
  if (state.error)
    return (
      <div className="state" role="alert">
        <AlertCircle />
        {state.error.message}
        <button onClick={state.reload}>다시 시도</button>
      </div>
    );
  return (
    <>
      {state.refreshError && (
        <div role="status" className="actions">
          <small>{refreshMessage}</small>
          <button onClick={state.reload} disabled={state.refreshing} aria-busy={state.refreshing}>
            다시 시도
          </button>
        </div>
      )}
      {children(state.data)}
    </>
  );
}
export function Empty({ children = "아직 등록된 항목이 없어요." }) {
  return (
    <div className="state">
      <Inbox size={24} />
      {children}
    </div>
  );
}
// A superseded request and an unmounted view both relinquish their result.
export function useRequestScope() {
  const current = useRef(null);
  const cancel = useCallback(() => {
    current.current?.abort();
    current.current = null;
  }, []);
  useEffect(() => cancel, [cancel]);
  function start() {
    cancel();
    current.current = new AbortController();
    return current.current.signal;
  }
  return { start, cancel };
}
export function useTask() {
  const gate = useRef(false),
    alive = useRef(true),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  return {
    busy,
    error,
    setError,
    run: async (fn) => {
      if (gate.current) return;
      gate.current = true;
      setBusy(true);
      setError("");
      try {
        await fn();
      } catch (e) {
        if (alive.current) setError(e.message || "다시 시도해주세요.");
      } finally {
        gate.current = false;
        if (alive.current) setBusy(false);
      }
    },
  };
}
export function Form({
  children,
  onSave,
  label = "저장",
  danger = false,
  disabled = false,
  resetOnSuccess = false,
}) {
  const t = useTask();
  return (
    <form
      className="form"
      onSubmit={(e) => {
        e.preventDefault();
        if (disabled) return;
        const form = e.currentTarget;
        const data = Object.fromEntries(new FormData(form));
        t.run(async () => {
          const saved = await onSave(data);
          if (resetOnSuccess && saved !== false) form.reset();
        });
      }}
    >
      <fieldset disabled={t.busy || disabled}>
        {children}
        <Feedback task={t} />
        <button
          className={danger ? "danger" : "primary"}
          type="submit"
          ref={t.error ? revealFeedback : undefined}
        >
          {t.busy ? "처리 중…" : label}
        </button>
      </fieldset>
    </form>
  );
}
function revealFeedback(node) {
  if (!node) return;
  if (document.activeElement === document.body || node.parentElement.contains(document.activeElement)) {
    node.scrollIntoView({ block: "nearest" });
  }
}
export function Feedback({ task, reveal = false }) {
  return task.error ? (
    <p role="alert" className="error" ref={reveal ? revealFeedback : undefined}>
      {task.error}
    </p>
  ) : null;
}
export function Action({ children, fn, ask, kind = "", disabled = false, pendingText, revealError, ...attrs }) {
  const t = useTask();
  const { feedback, ...buttonProps } = attrs;
  return (
    <span className="action">
      <button
        type="button"
        className={kind}
        disabled={disabled || t.busy}
        {...buttonProps}
        onClick={() => {
          if (!ask || window.confirm(ask)) t.run(fn);
        }}
      >
        {children}
      </button>
      {feedback}
      {pendingText && t.busy && <small role="status">{pendingText}</small>}
      <Feedback task={t} reveal={revealError} />
    </span>
  );
}
// Editing, deleting and completing all depend on the same version of the record.
export function RecordActions({ task, editTo, remove, complete, ask = "이 글을 삭제할까요?", disabled }) {
  const locked = disabled || task.busy;
  return (
    <>
      {locked ? <button type="button" disabled>수정</button> : (
        <Link className="button" to={editTo}>수정</Link>
      )}
      <button type="button" disabled={locked} onClick={() => {
        if (window.confirm(ask)) task.run(remove);
      }}>삭제</button>
      {complete && (
        <button type="button" disabled={locked} onClick={() => {
          if (window.confirm("이 물건을 완료 처리할까요?")) task.run(complete);
        }}>완료 처리</button>
      )}
      {task.busy && <small role="status">처리 중…</small>}
      <Feedback task={task} />
    </>
  );
}
function PasswordField({ label, input }) {
  const [visible, show] = useState(false);
  const control = useRef(null);
  const uid = React.useId();
  const id = input.id || uid;
  // Keep the same input, its autocomplete role and its value. Only the
  // visibility flag belongs to the toggle.
  useEffect(() => {
    if (!visible) return;
    const hide = () => show(false);
    const form = control.current.closest("form");
    const outside = (event) => {
      if (!control.current?.contains(event.target)) hide();
    };
    document.addEventListener("pointerdown", outside, true);
    window.addEventListener("blur", hide);
    form?.addEventListener("submit", hide);
    form?.addEventListener("reset", hide);
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("pagehide", hide);
    return () => {
      document.removeEventListener("pointerdown", outside, true);
      window.removeEventListener("blur", hide);
      form?.removeEventListener("submit", hide);
      form?.removeEventListener("reset", hide);
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("pagehide", hide);
    };
  }, [visible]);
  useEffect(() => {
    if (input.readOnly) show(false);
  }, [input.readOnly]);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="password-field" ref={control}
        onKeyDown={e => { if (e.key === "Escape") show(false); }}
        onBlur={e => { if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) show(false); }}>
        <input {...input} id={id} type={visible && !input.readOnly ? "text" : "password"}
          spellCheck={false} autoCorrect="off" autoCapitalize="none" />
        <button type="button" aria-controls={id} disabled={input.disabled || input.readOnly}
          onClick={() => show(v => !v)}>
          <span className="sr">{label} </span>{visible ? "숨기기" : "표시"}
        </button>
      </div>
    </div>
  );
}
export function Field({
  name,
  label,
  type = "text",
  options,
  optional = false,
  value,
  controlled = false,
  ...props
}) {
  const common = { name, ...(controlled ? { value } : { defaultValue: value }), required: !optional, ...props };
  if (type === "password") return <PasswordField label={label} input={common} />;
  return (
    <label className="field">
      <span>{label}</span>
      {options ? (
        <select {...common}>
          {options.map((v) => {
            const [k, s] = Array.isArray(v) ? v : [v, v];
            return (
              <option key={k} value={k}>
                {s}
              </option>
            );
          })}
        </select>
      ) : type === "textarea" ? (
        <textarea rows="4" {...common} />
      ) : (
        <input type={type} {...common} />
      )}
    </label>
  );
}
export function Title({ title, back, action, sub }) {
  return (
    <header className="pagehead">
      <div>
        {back && (
          <Link className="back" to={history.state?.fromInbox ? "/inbox" : back} returnToList>
            <ChevronLeft size={16} /> {history.state?.fromInbox ? "알림함으로" : "돌아가기"}
          </Link>
        )}
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {action}
    </header>
  );
}
export function Section({ title, to, moreLabel, children, headingRef }) {
  return (
    <section className="section">
      <header>
        <h2 ref={headingRef} tabIndex={headingRef ? -1 : undefined}>{title}</h2>
        {to && (
          <Link className="more" to={to} aria-label={moreLabel}>
            전체보기 <ChevronRight size={15} />
          </Link>
        )}
      </header>
      {children}
    </section>
  );
}
export function Row({
  to,
  title,
  meta,
  end,
  icon: Icon,
  tone = "mint",
  pageItem,
  children,
}) {
  const body = (
    <>
      {Icon && (
        <span className={"tile " + tone}>
          <Icon size={21} />
        </span>
      )}
      <span className="rowbody">
        <strong>{title}</strong>
        {meta && <small>{meta}</small>}
      </span>
      {end && <span className="rowend">{end}</span>}
      {children}
      {to && <ChevronRight size={16} className="chev" />}
    </>
  );
  return to ? (
    <Link className="row" to={to}>
      {body}
    </Link>
  ) : (
    <div className="row" data-page-item={pageItem} tabIndex={pageItem ? -1 : undefined}>{body}</div>
  );
}
export function SearchBox({
  value,
  onChange,
  label = "검색",
  placeholder = label,
}) {
  return (
    <label className="search">
      <Search size={18} />
      <input
        aria-label={label}
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}
export function Pager({ page, set, more }) {
  return page > 0 || more ? (
    <nav className="pager" aria-label="페이지">
      <button disabled={!page} onClick={() => set(page - 1)}>
        이전
      </button>
      <span>{page + 1}페이지</span>
      <button disabled={!more} onClick={() => set(page + 1)}>
        다음
      </button>
    </nav>
  ) : null;
}
export const fmt = (n) =>
  n == null ? "미확인" : Number(n).toLocaleString("ko-KR");
export const date = (v) =>
  v
    ? new Date(v).toLocaleDateString("ko-KR", {
        month: "short",
        day: "numeric",
      })
    : "";
export function Extras({ children, title = "더 보기" }) {
  return (
    <details className="extra">
      <summary>{title}</summary>
      <div>{children}</div>
    </details>
  );
}

function PhotoViewer({ url, label, close }) {
  const dialog = useRef(null);
  useLayoutEffect(() => {
    const el = dialog.current;
    el.showModal();
    return () => el.close();
  }, []);

  // Keep the full-size image outside the thumbnail's gallery, form or chat bubble.
  return createPortal(
    <dialog
      ref={dialog}
      className="photo-viewer"
      aria-label={label + " 크게 보기"}
      onCancel={(event) => { event.preventDefault(); close(); }}
      onClick={(event) => { if (event.target === event.currentTarget) close(); }}
    >
      <button type="button" aria-label="사진 닫기" onClick={close}>
        <X size={26} aria-hidden="true" />
      </button>
      <img
        src={url}
        alt={label}
        onLoad={({ currentTarget: photo }) => {
          // Leave the empty space around the fitted image clickable.
          photo.style.setProperty("--photo-ratio", photo.naturalWidth / photo.naturalHeight);
        }}
      />
    </dialog>,
    document.body,
  );
}

export function SecureImage({ load, label, download = false }) {
  const [url, set] = useState(""),
    [expanded, expand] = useState(false),
    [error, fail] = useState(false),
    [attempt, retry] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    let uri;
    load(c.signal).then(
      (blob) => {
        if (!c.signal.aborted) {
          uri = URL.createObjectURL(blob);
          set(uri);
        }
      },
      () => {
        if (!c.signal.aborted) fail(true);
      },
    );
    return () => {
      c.abort();
      if (uri) URL.revokeObjectURL(uri);
    };
  }, [attempt]);
  return error ? (
    <span>
      <span role="alert">사진을 열 수 없어요.</span>
      <button
        type="button"
        aria-label={label + " 다시 불러오기"}
        onClick={() => {
          fail(false);
          retry((n) => n + 1);
        }}
      >
        다시 불러오기
      </button>
    </span>
  ) : url ? (
    <figure>
      <button
        className="photo-open"
        type="button"
        aria-label={label + " 크게 보기"}
        aria-haspopup="dialog"
        onClick={() => expand(true)}
      >
        <img
          src={url}
          alt={label}
          onError={() => {
            expand(false);
            set("");
            fail(true);
          }}
        />
      </button>
      {expanded && <PhotoViewer url={url} label={label} close={() => expand(false)} />}
      {download && (
        <a href={url} download="haazy-photo.jpg">
          사진 저장
        </a>
      )}
    </figure>
  ) : (
    <span role="status">사진 불러오는 중…</span>
  );
}
export async function asset(file) {
  if (
    !file ||
    !["image/png", "image/jpeg"].includes(file.type) ||
    file.size <= 0 ||
    file.size > 5 * 1024 * 1024
  )
    throw Error("5 MiB 이하 JPEG·PNG를 선택해주세요.");
  let im;
  try {
    im = await createImageBitmap(file);
  } catch {
    throw Error("사진을 열 수 없어요. 다른 JPEG 또는 PNG 파일을 선택해주세요.");
  }
  const { width, height } = im;
  im.close();
  if (width * height > 20000000)
    throw Error("2천만 화소 이하 사진을 선택해주세요.");
  return {
    file,
    uri: file.name,
    width,
    height,
    fileSize: file.size,
    mimeType: file.type,
  };
}
export function FilePick({ onFiles, multiple = true, disabled = false, inputRef, describedBy }) {
  const restore = useRef(null);
  useLayoutEffect(() => {
    // Decoding disables the input. Don't pull focus back if the user moved on.
    if (disabled || !restore.current) return;
    if (document.activeElement === document.body) restore.current.focus({ preventScroll: true });
    restore.current = null;
  });
  return (
    <label className="upload">
      <ImagePlus size={19} />
      사진 선택
      <input
        ref={inputRef}
        type="file"
        aria-label="사진 선택"
        aria-describedby={describedBy}
        accept="image/png,image/jpeg"
        disabled={disabled}
        multiple={multiple}
        onChange={(e) => {
          if (e.currentTarget === document.activeElement) restore.current = e.currentTarget;
          onFiles(Array.from(e.target.files));
          e.target.value = "";
        }}
      />
    </label>
  );
}
export const uuid = () => crypto.randomUUID();
export function useRequestKey() {
  const keys = useRef(new Map());
  return {
    get(value) {
      if (!keys.current.has(value)) keys.current.set(value, uuid());
      return keys.current.get(value);
    },
    // A new submission can have the same content as a confirmed write.
    confirm(value) {
      keys.current.delete(value);
    },
  };
}
