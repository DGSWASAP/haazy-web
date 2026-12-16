import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { matchesBoardText } from "../services/boardSearch";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  Coins,
  Heart,
  HandHelping,
  PackageCheck,
  MapPin,
  MessageSquareText,
  ScanSearch,
  Pause,
  Play,
} from "lucide-react";
import { C, E, L, Me, Notices } from "../data";
import { requestPhoto } from "../services/api/photoResponse";
import { getErrandStatusLabel } from "../constants/errands";
import {
  Avatar,
  Link,
  Section,
  Row,
  Result,
  Empty,
  useData,
  useListData,
  useBoardView,
  useMediaQuery,
  useApp,
  fmt,
  date,
  SearchBox,
} from "./common";

function useHomeImage(defer, layoutReady) {
  const mobileQuery = "(max-width: 700px)";
  const margin = 120;
  const ref = useRef(null);
  const [near, setNear] = useState(() =>
    defer && (!matchMedia(mobileQuery).matches || typeof IntersectionObserver !== "function"),
  );
  const ready = !defer || near;
  const reveal = () => setNear(true);

  useLayoutEffect(() => {
    const target = ref.current;
    if (ready || !layoutReady || !target) return;
    const mobile = matchMedia(mobileQuery);
    const { top, bottom } = target.getBoundingClientRect();
    if (!mobile.matches || typeof IntersectionObserver !== "function" ||
        (top < innerHeight + margin && bottom > -margin)) {
      setNear(true);
      return;
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) setNear(true);
    }, { rootMargin: `${margin}px 0px` });
    const resize = () => {
      if (!mobile.matches) setNear(true);
    };
    observer.observe(target);
    mobile.addEventListener("change", resize);
    return () => {
      observer.disconnect();
      mobile.removeEventListener("change", resize);
    };
  }, [ready, layoutReady]);

  return { ref, ready, reveal };
}

export function ItemPicture({ url, load, alt = "", kind, ready = true }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    if (!url || !ready) return;
    const controller = new AbortController();
    let local;
    load(controller.signal)
      .then((blob) => {
        if (!controller.signal.aborted) {
          local = URL.createObjectURL(blob);
          setSrc({ url, local });
        }
      })
      .catch(() => {});
    return () => {
      controller.abort();
      if (local) URL.revokeObjectURL(local);
    };
  }, [url, ready]);
  if (kind && (!url || src?.url !== url)) {
    const Icon = { errand: HandHelping, lost: ScanSearch, found: PackageCheck }[kind];
    return (
      <span aria-hidden="true" className={"photohint " + kind + (url ? "" : " no-photo")}>
        <Icon size={24} strokeWidth={1.55} />
      </span>
    );
  }
  return (
    <img
      className="itempic"
      src={url && src?.url === url ? src.local : "/brand/logo.webp"}
      alt={alt}
      loading="lazy"
      onError={() => setSrc(null)}
    />
  );
}
export function ErrandCard({ item, compact = false, board = false }) {
  const photo = E.getErrandPhotos(item)[0],
    status = item.workflowStatus || item.status;
  return (
    <Link
      className={compact ? "offer compact" : "offer"}
      to={"/errands/" + item.id}
    >
      <div className="offerimg">
        <ItemPicture
          kind={board ? "errand" : undefined}
          url={photo?.url}
          load={(signal) => requestPhoto(photo.url, undefined, signal)}
        />
      </div>
      <div className="offerbody">
        <span
          className={
            "availability " + (status === "MATCHING" ? "" : "occupied")
          }
        >
          {getErrandStatusLabel(status)}
        </span>
        <h3>{item.title}</h3>
        <span className="offerloc">
          <MapPin size={13} />
          <span>{item.location || "교내"}</span>
        </span>
      </div>
      <b className={item.price >= 100_000_000 ? "amount long" : "amount"}>
        {fmt(item.price)}
        <span>P</span>
      </b>
    </Link>
  );
}
export function PostRow({ p, deferPhoto = false, layoutReady = true }) {
  const photo = p.imageUrls?.[0];
  const image = useHomeImage(deferPhoto && Boolean(photo), layoutReady);
  return (
    <Link to={"/community/" + p.id} className="postrow" onFocus={deferPhoto && photo ? image.reveal : undefined}>
      {p.imageUrls?.length > 0 && (
        <span className="postthumb" ref={image.ref}>
          <ItemPicture
            url={photo}
            load={(s) => C.getCommunityPhoto(p.id, photo, s)}
            alt="사진 첨부"
            ready={image.ready}
          />
        </span>
      )}
      <div>
        <small>{p.category}</small>
        <h3>{p.title}</h3>
        <span>
          {p.name} · {p.time}
        </span>
      </div>
      {(p.likesCount != null || p.commentsCount != null) && (
        <span className="postcounts">
          {p.likesCount != null && (
            <span>
              <Heart size={14} aria-hidden="true" />
              <span className="sr">좋아요 </span>{p.likesCount}
            </span>
          )}
          {p.commentsCount != null && (
            <span>
              <MessageSquareText size={14} aria-hidden="true" />
              <span className="sr">댓글 </span>{p.commentsCount}
            </span>
          )}
        </span>
      )}
    </Link>
  );
}
const posterDescriptions = [
  "막히면 부탁해. 잘하면 도와줘. 코딩부터 공부까지 학교에서 서로 도와요.",
  "네가 잘하는 게 누군가에겐 큰 도움. 코딩과 공부, 작은 부탁까지 함께 해결해요.",
  "혼자 끙끙? 같이 haazy! 코드 질문부터 잃어버린 이어폰 찾기까지 우리 학교에서 연결해요.",
  "막힌 코드부터 잃어버린 물건까지. 채팅으로 도움을 주고받고 분실물을 등록해요.",
  "부탁도, 질문도, 분실물도. 학교에서 필요한 연결을 한곳에 모았어요.",
  "학교생활, 혼자 해결하지 마. 코드 설명을 부탁하고 같이 공부할 친구를 찾고 분실물을 올려요.",
  "작은 부탁이 가까운 학교를 만든다. 묻고 돕고 찾는 우리 학교생활.",
  "혼자 고민하던 순간, 연결이 시작된다. 코드가 안 풀리거나 물건을 잃어버렸다면 우리 학교에 물어봐요.",
  "학교생활 퀘스트, 혼자 깨지 마. 막힌 코드 질문하기, 필요한 도움 부탁하기, 분실물 등록하기.",
];
function PosterGallery({ layoutReady }) {
  const count = posterDescriptions.length;
  const reducedMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
  const [index, select] = useState(2),
    [open, setOpen] = useState(false),
    [playing, setPlaying] = useState(!reducedMotion),
    [hovered, setHovered] = useState(false),
    [inView, setInView] = useState(() => typeof IntersectionObserver !== "function"),
    [loaded, setLoaded] = useState(null),
    dialog = useRef(null);
  const image = useHomeImage(true, layoutReady);
  useEffect(() => {
    if (open) dialog.current.showModal();
  }, [open]);
  useEffect(() => {
    if (reducedMotion) setPlaying(false);
  }, [reducedMotion]);
  useEffect(() => {
    if (!image.ready || typeof IntersectionObserver !== "function") return;
    const observer = new IntersectionObserver(([entry]) => setInView(entry.isIntersecting));
    observer.observe(image.ref.current);
    return () => observer.disconnect();
  }, [image.ready, image.ref]);
  useEffect(() => {
    if (!playing || !inView || hovered || open || loaded !== index) return;
    let timer;
    function schedule() {
      clearTimeout(timer);
      if (!document.hidden) {
        timer = setTimeout(() => select((index + 1) % count), 5500);
      }
    }
    document.addEventListener("visibilitychange", schedule);
    schedule();
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", schedule);
    };
  }, [playing, inView, hovered, open, loaded, index, count]);
  function move(direction) {
    setPlaying(false);
    select((index + direction + count) % count);
  }
  return (
    <section
      className="posterpanel"
      aria-label="홍보 포스터"
      onFocus={({ target }) => {
        image.reveal();
        if (target.matches(":focus-visible")) setPlaying(false);
      }}
      onPointerEnter={(event) => {
        if (event.pointerType === "mouse") setHovered(true);
      }}
      onPointerLeave={() => setHovered(false)}
    >
      <header>
        <h2>
          사용자와 만드는 <img src="/brand/wordmark-deco.svg" alt="haazy" />
        </h2>
      </header>
      <button
        className="posterthumb"
        ref={image.ref}
        aria-label="포스터 크게 보기"
        aria-describedby="poster-description"
        onClick={() => {
          image.reveal();
          setOpen(true);
        }}
      >
        <img
          src={image.ready ? "/brand/poster-" + (index + 1) + ".webp" : undefined}
          onLoad={() => setLoaded(index)}
          onError={() => setLoaded(index)}
          alt=""
        />
        <span>
          <ArrowUpRight size={16} />
        </span>
      </button>
      <span id="poster-description" className="sr" aria-live={playing ? "off" : "polite"} aria-atomic="true">
        {count}장 중 {index + 1}번째. {posterDescriptions[index]}
      </span>
      <div className="posternav">
        <span>홍보 포스터</span>
        <div>
          <button
            aria-label={playing ? "포스터 자동 넘김 정지" : "포스터 자동 넘김 시작"}
            onClick={() => setPlaying(!playing)}
          >
            {playing ? <Pause size={14} /> : <Play size={14} />}
          </button>
          <button onClick={() => move(-1)} aria-label="이전 포스터">
            <ArrowLeft size={15} />
          </button>
          <small aria-hidden="true">{index + 1} / {count}</small>
          <button onClick={() => move(1)} aria-label="다음 포스터">
            <ArrowRight size={15} />
          </button>
        </div>
      </div>
      {open && (
        <dialog
          ref={dialog}
          aria-label={"홍보 포스터 " + (index + 1) + "번"}
          onClose={() => setOpen(false)}
        >
          <img
            className="posterlarge"
            src={"/brand/poster-" + (index + 1) + ".webp"}
            alt={posterDescriptions[index]}
          />
          <button autoFocus onClick={() => dialog.current.close()}>
            닫기
          </button>
        </dialog>
      )}
    </section>
  );
}
function FeaturedErrands({ items }) {
  const track = useRef(null),
    [movable, setMovable] = useState(false),
    [play, setPlay] = useState(
      () => !matchMedia("(prefers-reduced-motion: reduce)").matches,
    );
  useEffect(() => {
    const el = track.current,
      observer = new ResizeObserver(() =>
        setMovable(el.scrollWidth > el.clientWidth + 2),
      );
    observer.observe(el);
    const motion = matchMedia("(prefers-reduced-motion: reduce)"),
      changed = () => {
        if (motion.matches) setPlay(false);
      };
    motion.addEventListener("change", changed);
    return () => {
      observer.disconnect();
      motion.removeEventListener("change", changed);
    };
  }, [items.length]);
  function move(direction) {
    const el = track.current;
    if (!el) return;
    const step = el.children[1]?.offsetLeft - el.children[0]?.offsetLeft;
    if (!(step > 0)) return;
    const end = el.scrollWidth - el.clientWidth;
    const target =
      direction > 0 && el.scrollLeft >= end - 2
        ? 0
        : direction < 0 && el.scrollLeft <= 2
          ? end
          : el.scrollLeft + direction * step;
    el.scrollTo({
      left: target,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }
  useEffect(() => {
    if (!movable || !play) return;
    const timer = setInterval(() => {
      if (!document.hidden) move(1);
    }, 5500);
    return () => clearInterval(timer);
  }, [movable, play]);
  return (
    <div className="featuretrack">
      <div
        className="showcase"
        ref={track}
        onFocus={({ target }) => {
          setPlay(false);
          if (movable && target.matches(":focus-visible")) {
            target.scrollIntoView({ block: "nearest", inline: "center", behavior: "instant" });
          }
        }}
        onPointerDown={() => setPlay(false)}
      >
        {items.map((x) => (
          <ErrandCard key={x.id} item={x} />
        ))}
      </div>
      {movable && (
        <div className="carouselfoot">
          <button
            aria-label="이전 심부름"
            onClick={() => {
              setPlay(false);
              move(-1);
            }}
          >
            <ArrowLeft size={14} />
          </button>
          <button
            aria-label={play ? "자동 넘김 정지" : "자동 넘김 시작"}
            onClick={() => setPlay(!play)}
          >
            {play ? <Pause size={13} /> : <Play size={13} />}
          </button>
          <button
            aria-label="다음 심부름"
            onClick={() => {
              setPlay(false);
              move(1);
            }}
          >
            <ArrowRight size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
function Balance() {
  const points = useData((s) => Me.getMyPointSummary(undefined, s));
  const content = (
    <>
      <span><Coins size={17} /> 내 포인트</span>
      <Result state={points}>
        {(p) => <b>{fmt(p.availableBalance)} P</b>}
      </Result>
    </>
  );
  return points.error ? (
    <div className="balance">{content}</div>
  ) : (
    <Link className="balance" to="/me/points">{content}</Link>
  );
}
export function Home() {
  const { user } = useApp(),
    [{ search }, updateView] = useBoardView({ search: "" }),
    showBalance = !useMediaQuery("(max-width: 700px)");
  const errands = useListData("errands", ["home", 0, 20], (s) => E.listErrands({ size: 20 }, undefined, s));
  const community = useListData("community", ["home", 0, 8], (s) =>
    C.listPosts(undefined, s, { page: 0, size: 8 }),
  );
  const notices = useListData("notices", ["home", 0, 2], (s) =>
    Notices.listNotices({ size: 2 }, undefined, s),
  );
  const lost = useListData("lost", ["items"], (s) => L.listLostItems(undefined, s));
  // The mobile sections stack. Wait for the preceding placeholders to settle
  // before testing where an image falls relative to the viewport.
  const communityPositionReady = !errands.busy && !lost.busy;
  const matches = (x) => matchesBoardText(x, search);
  const available = (errands.data?.content ?? [])
    .filter((x) => (x.workflowStatus || x.status) === "MATCHING" && matches(x)).slice(0, 3);
  const showBoth = available.length > 0 && !search.trim();
  const noResults = search.trim() ? "검색 결과가 없어요." : undefined;
  return (
    <div className="homeview">
      <header className="homeheading">
        <div className="home-modes">
          <h1>홈</h1>
          <Link to="/errands/random">
            <svg aria-hidden="true" width="15" height="20" viewBox="0 0 22 29" fill="none" stroke="currentColor">
              <circle cx="10" cy="10" r="9" strokeWidth="2" />
              <path d="M3 15.5V24C3 26.2 4.8 28 7 28H13C15.2 28 17 26.2 17 24V15.56M17 21L21.5 17" strokeWidth="2" />
            </svg>
            랜덤 매칭
          </Link>
        </div>
        <SearchBox
          label="홈에서 검색"
          placeholder="심부름, 분실물, 게시글 검색"
          value={search}
          onChange={search => updateView({ search })}
        />
      </header>
      <div className="homecolumns">
        <div className="homestream">
          <Section
            title={showBoth ? (
              <>
                지금 핫한 심부름 <span aria-hidden="true">🔥</span>
              </>
            ) : "모집 중인 심부름"}
            to="/errands"
            moreLabel="심부름 전체보기"
          >
            <Result state={errands}>
              {() =>
                available.length ? (
                  <FeaturedErrands items={available} />
                ) : (
                  <Empty>{noResults ?? "모집 중인 심부름이 없어요."}</Empty>
                )
              }
            </Result>
          </Section>
          {showBoth && (
            <Section title="모집 중인 심부름" to="/errands" moreLabel="심부름 전체보기">
              <div className="offerlist">
                {available.map((x) => (
                  <ErrandCard key={x.id} item={x} compact />
                ))}
              </div>
            </Section>
          )}
          <Section title="분실물 · 습득물" to="/lost" moreLabel="분실물·습득물 전체보기">
            <Result state={lost}>
              {(d) => {
                const rows = d.filter(matches).slice(0, 3);
                return rows.length ? (
                  <div className="panel">
                    {rows.map((x) => (
                      <Row
                        key={x.id}
                        icon={ScanSearch}
                        title={x.title}
                        meta={x.location}
                        to={"/lost/" + x.id}
                      />
                    ))}
                  </div>
                ) : (
                  <Empty>{noResults}</Empty>
                );
              }}
            </Result>
          </Section>
          <Section title="현재 일어나는 일들 👀" to="/community" moreLabel="커뮤니티 전체보기">
            <div className="panel">
              <Result state={community}>
                {(d) =>
                  d.some(matches) ? (
                    d
                      .filter(matches)
                      .slice(0, 3)
                      .map((p) => (
                        <PostRow key={p.id} p={p} deferPhoto layoutReady={communityPositionReady} />
                      ))
                  ) : (
                    <Empty>{noResults}</Empty>
                  )
                }
              </Result>
            </div>
          </Section>
        </div>
        <aside className="homeaside" aria-label="내 정보와 소식">
          <div className="mycard">
            <div className="railprofile">
              <Avatar id={user.avatarId} />
              <div>
                <strong>{user.nickname}</strong>
                <small>{user.tier || "내 프로필"}</small>
              </div>
              <Link className="iconbtn" to="/me" aria-label="마이페이지 열기">
                <ChevronRight size={17} />
              </Link>
            </div>
            {showBalance && <Balance />}
          </div>
          <PosterGallery layoutReady={communityPositionReady && !community.busy} />
          <Section title="공지사항" to="/notices" moreLabel="공지사항 전체보기">
            <div className="panel">
              <Result state={notices}>
                {(p) =>
                  p.content.length ? (
                    p.content.map((n) => (
                      <Row
                        key={n.id}
                        title={n.title}
                        meta={date(n.createdAt)}
                        to={"/notices/" + n.id}
                      />
                    ))
                  ) : (
                    <Empty />
                  )
                }
              </Result>
            </div>
          </Section>
        </aside>
      </div>
    </div>
  );
}
