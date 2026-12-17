import { OfflineChats } from "./ui/offlineChats";
import { bindChatSession, confirmMember, clearChats } from "./services/chatStorage";
import React, { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";
import {
  House,
  MessagesSquare,
  HandHelping,
  ScanSearch,
  MessageCircle,
  Bell,
  UserRound,
  Settings,
  ChevronLeft,
  ChevronRight,
  PanelLeftClose,
  Menu,
  Pencil,
  BookOpen,
  LogOut,
  ShieldCheck,
  X,
  Megaphone,
  Compass,
  CirclePlus,
  Send,
} from "lucide-react";
import { Auth, Me, Inbox } from "./data";
import { unconfirmedPatch } from "./services/api/patchResult";
import { getSession, getSessionRevision, sessionCleanupFailed, subscribeSession } from "./services/session";
import { prepareBoardList, prepareExplore } from "./services/boardLists";
import { prepareChatPage } from "./services/initialChatPage";
import { Avatar, Context, Link, go, useData, Result, Action } from "./ui/common";
import { useProfileHandoff } from "./ui/authorProfile";
import { Home } from "./ui/home";
import { AuthPage } from "./ui/auth";
import { boardConfig } from "./ui/boardConfig";
import { lazyRoute as lazy, RouteContent } from "./ui/routeContent";
import { VersionUpdate } from "./ui/versionUpdate";
import "./style.css";
import "./design.css";

const Explore = lazy(() => import("./ui/explore").then(({ Explore }) => ({ default: Explore })));
const BoardList = lazy(() => import("./ui/boardList"));
const Boards = lazy(() => import("./ui/boards").then(({ Boards }) => ({ default: Boards })));
const ChatPages = lazy(() => import("./ui/chat").then(({ ChatPages }) => ({ default: ChatPages })));
const AdminPages = lazy(() => import("./ui/admin").then(({ AdminPages }) => ({ default: AdminPages })));
const Account = lazy(() => import("./ui/account").then(({ Account }) => ({ default: Account })));
const RandomMatching = lazy(() => import("./ui/randomMatching"));
const GuidesPage = lazy(() => import("./ui/account").then(({ GuidesPage }) => ({ default: GuidesPage })));

// A bookmark already identifies its screen. Overlap only static code with
// the profile check. Mounting the page and reading its data still wait.
function preloadBookmark(route) {
  const path = route.split("?")[0];
  let screen;
  if (/^\/chats(?:\/(?:new|\d+(?:\/members)?))?$/.test(path)) screen = ChatPages;
  else if (/^\/(?:inbox|me|settings|notices(?:\/\d+)?)$/.test(path)) screen = Account;
  else if (path === "/explore") screen = Explore;
  else if (/^\/(?:errands|lost|community)$/.test(path)) screen = BoardList;
  else if (/^\/(?:errands|lost|community)\/\d+$/.test(path)) screen = Boards;

  // RouteContent handles failed imports if this is still the destination.
  screen?.preload().catch(() => {});
}

function BoardPost({ parts }) {
  const [kind, id] = parts;
  // Commit the read while the article/editor chunk loads. A route change
  // still disposes the ordinary detail request, without retaining a result.
  const state = useData((signal) => boardConfig[kind].read(id, undefined, signal), [kind, id], {
    enabled: id !== "new",
  });
  return <Boards parts={parts} state={state} />;
}

const nav = [
  ["/", "홈", House],
  ["/explore", "전체보기", Compass],
  ["/errands", "심부름", HandHelping],
  ["/community", "커뮤니티", MessagesSquare],
  ["/lost", "분실물", ScanSearch],
  ["/chats", "채팅", MessageCircle],
];
const personal = [
  ["/inbox", "알림함", Bell],
  ["/notices", "공지사항", Megaphone],
  ["/me", "마이페이지", UserRound],
  ["/settings", "설정", Settings],
];
// A late badge response should only update the bell. Keep the full page
// independent of this small read, including while a form is being edited.
function NotificationStatus({ path, inboxUntil }) {
  const inbox = useData(
    (s) => path === "/inbox" ? null : Inbox.listNotifications({ page: 0, size: 1 }, undefined, s),
    [path],
  );
  const newUntil = path === "/inbox" ? inboxUntil : inbox.data?.newUntil;
  return <NewNotification key={newUntil} until={newUntil} />;
}
function NewNotification({ until }) {
  const [now, setNow] = useState(Date.now);
  const deadline = Date.parse(until);
  useEffect(() => {
    if (!(deadline > now)) return;
    const timer = setTimeout(() => setNow(Date.now()), Math.min(deadline - Date.now(), 2147483647));
    return () => clearTimeout(timer);
  }, [deadline, now]);
  return (
    <>
      {deadline > now && <i aria-hidden="true" />}
      <span className="sr" id="notification-status">{deadline > now ? "새 알림이 있어요." : ""}</span>
    </>
  );
}
function revealTextarea({ target }) {
  // Native focus scrolling can reveal only the caret, including on a zoomed desktop.
  if (!target.matches("textarea")) return;
  requestAnimationFrame(() => {
    if (document.activeElement === target) target.scrollIntoView({ block: "nearest" });
  });
}
function Layout({ user, route, onProfile, onLogout, profileRefresh }) {
  const [open, setOpen] = useState(false),
    [message, setMessage] = useState(null),
    [inboxUntil, setInboxUntil] = useState(null);
  const profileHandoff = useProfileHandoff(route);
  // The editor can be reopened while a previous save is still on the wire.
  const savingProfile = useRef(false);
  async function saveProfile(write) {
    if (savingProfile.current)
      throw Error("앞선 변경을 저장 중이어서 이번 수정은 보내지 않았어요. 잠시 후 다시 저장해주세요.");
    savingProfile.current = true;
    try {
      const updated = await write();
      if (updated.id !== user.id) throw unconfirmedPatch(Error("프로필 저장 결과를 확인해주세요."));
      onProfile(updated);
    } finally {
      savingProfile.current = false;
    }
  }
  const notice = message?.route === route ? message.text : "";
  function announce(text, destination) {
    setMessage(text ? { text, route: destination ?? route, inline: !!destination } : null);
  }
  const path = route.split("?")[0],
    parts = path.split("/").filter(Boolean),
    key = parts[0] || "home";
  // The desktop chat rail stays mounted when only the selected room changes.
  const pageKey = /^\/chats(?:\/\d+)?$/.test(path) ? "chats" : route;
  const active =
    (path === "/errands/random" && "랜덤 매칭") ||
    ([...nav, ...personal].find(([p]) =>
      p === "/" ? path === "/" : path === p || path.startsWith(p + "/"),
    ) || [])[1] ||
    {
      admin: "운영 관리",
      members: "회원 프로필",
      guides: "이용 안내",
      write: "글쓰기",
    }[key] ||
    "Haazy";
  useEffect(() => {
    setOpen(false);
    setMessage((current) => current?.route === route ? current : null);
    document.title = active + " · Haazy";
    window.scrollTo(0, 0);
    document.querySelector("main")?.focus({ preventScroll: true });
  }, [route]);
  useEffect(() => {
    const cb = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", cb);
    return () => document.removeEventListener("keydown", cb);
  }, []);
  const closeMenu = () => setOpen(false);
  const links = (items) =>
    items.map(([p, label, Icon]) => (
      <Link
        to={p}
        key={p}
        onNavigate={closeMenu}
        aria-current={
          (p === "/" ? path === "/" : path === p || path.startsWith(p + "/"))
            ? "page"
            : undefined
        }
      >
        <Icon size={20} />
        {label}
      </Link>
    ));
  useEffect(() => {
    if (!open) return;
    const sidebar = document.getElementById("sidebar"),
      focusables = () =>
        Array.from(
          sidebar.querySelectorAll("a[href],button:not([disabled])"),
        ).filter((el) => el.getClientRects().length);
    focusables()[0]?.focus();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const trap = (e) => {
      if (e.key !== "Tab") return;
      const nodes = focusables(),
        first = nodes[0],
        last = nodes.at(-1);
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    const media = matchMedia("(min-width: 901px)");
    const resize = () => {
      if (media.matches) setOpen(false);
    };
    document.addEventListener("keydown", trap);
    media.addEventListener("change", resize);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", trap);
      media.removeEventListener("change", resize);
      if (route === location.pathname + location.search)
        document.querySelector(".menubtn")?.focus({ preventScroll: true });
    };
  }, [open]);
  let content;
  if (key === "home") content = <Home />;
  else if (path === "/errands/random") content = <RandomMatching />;
  else if (key === "explore") content = <Explore />;
  else if (["errands", "community", "lost", "write"].includes(key))
    content = key === "write" || !parts[1]
      ? <BoardList kind={key} />
      : <BoardPost parts={parts} />;
  else if (key === "chats") content = <ChatPages parts={parts} />;
  else if (key === "admin")
    content =
      user.grade === "ADMIN" ? (
        <AdminPages parts={parts} />
      ) : (
        <h1>관리자 권한이 필요합니다.</h1>
      );
  else if (key === "guides") content = <GuidesPage member />;
  else content = <Account parts={parts} />;
  return (
    <Context.Provider
      value={{
        user,
        saveProfile,
        profileHandoff,
        profileRefresh: {
          busy: profileRefresh.busy,
          reload() {
            if (savingProfile.current) {
              announce("프로필을 저장 중이에요. 저장 후 최신 정보를 확인합니다.");
              return;
            }
            if (!profileRefresh.busy) profileRefresh.reload();
          },
        },
        announce,
        setInboxUntil,
        route,
      }}
    >
      <a className="skip" href="#main">
        본문으로 이동
      </a>
      <div className="shell">
        {open && (
          <div
            className="veil"
            aria-hidden="true"
            onClick={() => setOpen(false)}
          />
        )}
        <div
          className={"sidebar " + (open ? "open" : "")}
          id="sidebar"
          role={open ? "dialog" : "complementary"}
          aria-modal={open || undefined}
          aria-label="탐색 메뉴"
        >
          <Link to="/" className="brand" onNavigate={closeMenu}>
            <img src="/brand/wordmark-deco.svg" alt="Haazy" />
          </Link>
          <button
            className="closemenu iconbtn"
            onClick={() => setOpen(false)}
            aria-label="메뉴 닫기"
          >
            <X />
          </button>
          <nav aria-label="주 메뉴">
            {links(nav)}
            <Link to="/write" className="navwrite" onNavigate={closeMenu}>
              <CirclePlus size={20} />
              글쓰기
            </Link>
            <div className="line" />
            {links(personal)}
            {user.grade === "ADMIN" &&
              links([["/admin", "운영 관리", ShieldCheck]])}
          </nav>
          <div className="sidefooter">
            <Link to="/guides" onNavigate={closeMenu}>
              <BookOpen size={17} /> 이용 안내
            </Link>
            <Action fn={onLogout}>
              로그아웃 <LogOut size={15} />
            </Action>
          </div>
        </div>
        <div className="workspace" inert={open || undefined}>
          <header className="topbar">
            <button
              className="menubtn iconbtn"
              aria-label="메뉴 열기"
              aria-expanded={open}
              aria-controls="sidebar"
              onClick={() => setOpen(!open)}
            >
              <Menu />
            </button>
            <span className="crumb">
              <Link to="/" className="crumbbrand" aria-label="Haazy 홈"><img src="/brand/wordmark-deco.svg" alt="" /></Link> <ChevronRight size={14} /> <strong>{active}</strong>
            </span>
            <div className="topactions">
              <VersionUpdate />
              {document.querySelector('meta[name="haazy-fixture"]') && (
                <small className="sampleflag">합성 미리보기</small>
              )}
              <Link
                to="/inbox"
                aria-label="알림함 열기"
                aria-describedby="notification-status"
                className="iconbtn bell"
              >
                <Bell size={20} />
                <NotificationStatus path={path} inboxUntil={inboxUntil} />
              </Link>
              <Link
                className="accountlink"
                to="/me"
                aria-label={user.nickname + " 마이페이지"}
              >
                <Avatar id={user.avatarId} />
                <strong>{user.nickname}</strong>
              </Link>
            </div>
          </header>
          <main data-page={key} id="main" tabIndex="-1" key={pageKey} onFocus={revealTextarea}>
            {notice && message.inline && (
              <div className="chatnotice">
                {notice}
                <button type="button" aria-label="안내 닫기" onClick={() => announce("")}>
                  <X size={16} />
                </button>
              </div>
            )}
            {key === "home" ? content : <RouteContent>{content}</RouteContent>}
          </main>
          <nav className="dock" aria-label="빠른 이동">
            {links([
              ["/explore", "둘러보기", Compass],
              ["/write", "글쓰기", CirclePlus],
              ["/chats", "채팅", Send],
              ["/", "홈", House],
              ["/me", "내 정보", UserRound],
            ])}
          </nav>
          <div className="sr" role="status">
            {notice}
          </div>
          {notice && !message.inline && (
            <button className="toast" onClick={() => announce("")}>
              {notice} ×
            </button>
          )}
        </div>
      </div>
    </Context.Provider>
  );
}
function Main() {
  const [token, setToken] = useState(() => getSession()?.accessToken),
    [route, setRoute] = useState(location.pathname + location.search),
    [logoutWarning, setLogoutWarning] = useState(false);
  useEffect(() => {
    let currentRoute = location.pathname + location.search;
    let cancelEntry;
    const root = document.getElementById("root");
    const suspend = (event) => {
      if (event.persisted) root.hidden = true;
    };
    const resume = (event) => {
      if (!event.persisted) return;
      // Reconcile the tab before showing a restored account or its drafts.
      flushSync(() => setToken(getSession()?.accessToken));
      root.hidden = false;
    };
    const changed = (event) => {
      const next = location.pathname + location.search;
      if (next === currentRoute) return;
      currentRoute = next;
      cancelEntry?.();
      cancelEntry = undefined;
      const session = navigator.onLine && event.detail?.fromLink && getSession();
      if (session && ["/community", "/errands", "/lost"].includes(next)) {
        const load = BoardList.preload();
        cancelEntry = prepareBoardList(next.slice(1));
        load.catch(cancelEntry);
      } else if (session && next === "/explore") {
        const load = Explore.preload();
        cancelEntry = prepareExplore();
        load.catch(cancelEntry);
      } else if (session && next === "/chats" && !ChatPages.hasStarted()) {
        const load = ChatPages.preload();
        cancelEntry = prepareChatPage(session);
        load.catch(cancelEntry);
      }
      setRoute(next);
    };
    window.addEventListener("popstate", changed);
    window.addEventListener("pagehide", suspend);
    window.addEventListener("pageshow", resume);
    const unsub = subscribeSession((t) => {
      cancelEntry?.();
      cancelEntry = undefined;
      setLogoutWarning(false);
      setToken(t);
    });
    return () => {
      window.removeEventListener("popstate", changed);
      window.removeEventListener("pagehide", suspend);
      window.removeEventListener("pageshow", resume);
      cancelEntry?.();
      unsub();
    };
  }, []);
  useEffect(() => {
    if (token && ["/login", "/signup", "/login/reset-password"].includes(route.split("?")[0])) go("/", true);
  }, [token, route]);
  const logout = async () => {
    const pending = Auth.logoutCurrentSession(token);
    if (!pending) return;
    go("/login", true);
    const { revision, remoteConfirmed } = await pending;
    if (!remoteConfirmed && revision === getSessionRevision()) setLogoutWarning(true);
  };
  if (!token)
    return route.split("?")[0] === "/guides" ? (
      <main className="publicpage" tabIndex="-1">
        <Link to="/login" className="back"><ChevronLeft size={16} /> 로그인으로 돌아가기</Link>
        <RouteContent><GuidesPage /></RouteContent>
      </main>
    ) : (
      <AuthPage
        key={route}
        route={route}
        logoutWarning={logoutWarning}
        storageWarning={sessionCleanupFailed()}
      />
    );
  return <SignedIn key={token} token={token} route={route} logout={logout} />;
}
function SignedIn({ token, route, logout }) {
  const [offline, setOffline] = useState(!navigator.onLine);
  const [binding, setBinding] = useState(null);
  const confirmed = useRef(null);
  const retry = useRef(null);
  useEffect(() => {
    let active = true;
    const session = getSession(token);
    const current = () => active && getSession(token)?.revision === session?.revision;
    bindChatSession(session, current).then(id => {
      if (current()) setBinding({ id });
    });
    const disconnect = () => {
      if (location.pathname === "/" || /^\/chats(?:\/|$)/.test(location.pathname)) setOffline(true);
    };
    const unavailable = () => setOffline(true);
    window.addEventListener("offline", disconnect);
    window.addEventListener("chat-disconnected", unavailable);

    return () => {
      active = false;
      window.removeEventListener("offline", disconnect);
      window.removeEventListener("chat-disconnected", unavailable);
    };
  }, [token]);
  useEffect(() => {
    if (!navigator.onLine && /^\/chats(?:[/?]|$)/.test(route)) setOffline(true);
  }, [route]);
  // A browser can remain "online" throughout a transport outage. Probe only
  // the profile, sharing one request between the timer, retry and online event.
  useEffect(() => {
    if (!offline || !binding) return;
    const controller = new AbortController();
    const { signal } = controller;
    let pending = false;
    async function reconnect() {
      if (pending || !navigator.onLine || signal.aborted) return;
      pending = true;
      try {
        const member = await Me.getMyProfile(token, signal);
        if (!signal.aborted && navigator.onLine && getSession(token)) {
          confirmed.current = member;
          setOffline(false);
        }
      } catch (error) {
        if (!signal.aborted && [401, 403].includes(error.status) && getSession(token)) {
          clearChats(binding.id);
          confirmed.current = { denied: error };
          setOffline(false);
        }
      } finally {
        pending = false;
      }
    }
    retry.current = reconnect;
    const timer = setInterval(() => { if (!document.hidden) reconnect(); }, 5000);
    window.addEventListener("online", reconnect);
    return () => {
      controller.abort();
      clearInterval(timer);
      window.removeEventListener("online", reconnect);
    };
  }, [offline, binding, token]);
  if (!binding) return <main className="state" role="status">로그인 확인 중…</main>;
  if (offline) return <OfflineChats sessionId={binding.id} route={route}
    retry={() => retry.current?.()} logout={logout} />;
  return <OnlineApp confirmed={confirmed} sessionId={binding.id} route={route} token={token} logout={logout} />;
}

function OnlineApp({ token, route, logout, sessionId, confirmed }) {
  // This component is remounted for each login. A profile refresh in the
  // same login must not switch the owner of the existing forms and lists.
  const memberId = useRef(null);
  const [afterSave, setAfterSave] = useState(false);
  const profile = useData(
    async (signal) => {
      const profileRead = confirmed.current?.denied ? Promise.reject(confirmed.current.denied) :
        confirmed.current ? Promise.resolve(confirmed.current) : Me.getMyProfile(token, signal);
      confirmed.current = null;
      if (memberId.current === null && !signal.aborted) preloadBookmark(route);
      const member = await profileRead.catch(error => {
        if (!signal.aborted && getSession(token)) {
          if ([401, 403].includes(error.status)) clearChats(sessionId);
          if (["NETWORK_ERROR", "REQUEST_TIMEOUT"].includes(error.code))
            window.dispatchEvent(new Event("chat-disconnected"));
        }
        throw error;
      });
      if (!signal.aborted) {
        if (memberId.current !== null && memberId.current !== member.id) {
          clearChats(sessionId);
          throw Error("회원 정보를 다시 확인해주세요.");
        }
        if (memberId.current === null)
          await confirmMember(sessionId, member.id, () => !signal.aborted && !!getSession(token));
        memberId.current = member.id;
      }
      return member;
    },
    [token],
    { keepOnReload: true, trackRefresh: true },
  );
  if (profile.error)
    return (
      <main className="state">
        <p role="alert">회원 정보를 불러오지 못했어요.</p>
        <button onClick={profile.reload}>다시 시도</button>
        <button onClick={logout}>로그아웃</button>
      </main>
    );
  return (
    <Result state={profile} refreshMessage={afterSave
      ? "프로필을 저장했지만 최신 회원 정보를 다시 불러오지 못했어요."
      : "최신 회원 정보를 불러오지 못해 이전 정보를 표시하고 있어요."}>
      {(user) =>
        user ? (
          <Layout
            route={route}
            user={user}
            onLogout={logout}
            onProfile={(saved) => {
              setAfterSave(true);
              profile.refreshWith(saved);
            }}
            profileRefresh={{
              busy: !!profile.refreshing,
              reload() {
                setAfterSave(false);
                profile.reload();
              },
            }}
          />
        ) : null
      }
    </Result>
  );
}
createRoot(document.getElementById("root")).render(<Main />);

if (import.meta.env.PROD && import.meta.env.MODE !== "demo" && "serviceWorker" in navigator) {
  navigator.serviceWorker.register("/chat-shell.js", { updateViaCache: "none" }).catch(() => {
    console.warn("오프라인 앱 화면을 준비하지 못했어요.");
  });
}
