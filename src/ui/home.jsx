import React, { useEffect, useRef, useState } from "react";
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
import { request } from "../services/api/api";
import { getErrandStatusLabel } from "../constants/errands";
import {
  Link,
  Section,
  Row,
  Result,
  Empty,
  useData,
  useListData,
  useApp,
  fmt,
  date,
  SearchBox,
} from "./common";

export function ItemPicture({ url, load, alt = "", kind }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    if (!url) return;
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
  }, [url]);
  if (kind && (!url || src?.url !== url)) {
    const Icon = { errand: HandHelping, lost: ScanSearch, found: PackageCheck }[kind];
    return <span aria-hidden="true" className={"photohint " + kind}><Icon size={24} strokeWidth={1.55} /></span>;
  }
  return (
    <img
      className="itempic"
      src={url && src?.url === url ? src.local : "/brand/logo.webp"}
      alt={alt}
      loading="lazy"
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
          load={(signal) =>
            request(photo.url, undefined, { responseType: "blob", signal })
          }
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
          {item.location || "교내"}
        </span>
      </div>
      <b className="amount">
        {fmt(item.price)}
        <span>P</span>
      </b>
    </Link>
  );
}
export function PostRow({ p }) {
  return (
    <Link to={"/community/" + p.id} className="postrow">
      {p.imageUrls?.length > 0 && (
        <span className="postthumb">
          <ItemPicture
            url={p.imageUrls[0]}
            load={(s) => C.getCommunityPhoto(p.id, p.imageUrls[0], s)}
            alt={p.title + " 사진"}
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
      <aside>
        {p.likesCount != null && (
          <span>
            <Heart size={14} /> {p.likesCount}
          </span>
        )}
        {p.commentsCount != null && (
          <span>
            <MessageSquareText size={14} /> {p.commentsCount}
          </span>
        )}
      </aside>
    </Link>
  );
}
function PosterGallery() {
  const [index, select] = useState(2),
    [open, setOpen] = useState(false),
    dialog = useRef(null);
  useEffect(() => {
    if (open) dialog.current.showModal();
  }, [open]);
  return (
    <section className="posterpanel">
      <header>
        <h2>
          사용자와 만드는 <img src="/brand/wordmark-deco.svg" alt="haazy" />
        </h2>
      </header>
      <button
        className="posterthumb"
        aria-label="포스터 크게 보기"
        onClick={() => setOpen(true)}
      >
        <img
          src={"/brand/poster-" + (index + 1) + ".webp"}
          alt={"Haazy 홍보 포스터 " + (index + 1)}
        />
        <span>
          <ArrowUpRight size={16} />
        </span>
      </button>
      <div className="posternav">
        <span>홍보 포스터</span>
        <div>
          <button
            onClick={() => select((index + 8) % 9)}
            aria-label="이전 포스터"
          >
            <ArrowLeft size={15} />
          </button>
          <small>{index + 1} / 9</small>
          <button
            onClick={() => select((index + 1) % 9)}
            aria-label="다음 포스터"
          >
            <ArrowRight size={15} />
          </button>
        </div>
      </div>
      {open && (
        <dialog ref={dialog} onCancel={() => setOpen(false)}>
          <img
            className="posterlarge"
            src={"/brand/poster-" + (index + 1) + ".webp"}
            alt={"Haazy 홍보 포스터 " + (index + 1)}
          />
          <button autoFocus onClick={() => setOpen(false)}>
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
  }, []);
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
        onFocus={() => setPlay(false)}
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
export function Home() {
  const { user } = useApp(),
    [search, setSearch] = useState("");
  const errands = useListData("errands", ["home", 0, 20], (s) => E.listErrands({ size: 20 }, undefined, s));
  const community = useListData("community", ["home", 0, 8], (s) =>
    C.listPosts(undefined, s, { page: 0, size: 8 }),
  );
  const notices = useListData("notices", ["home", 0, 2], (s) =>
    Notices.listNotices({ size: 2 }, undefined, s),
  );
  const lost = useListData("lost", ["items"], (s) => L.listLostItems(undefined, s)),
    points = useData((s) => Me.getMyPointSummary(undefined, s));
  const matches = (x) =>
    [x.title, x.body, x.location, x.name].some((v) =>
      v?.toLowerCase().includes(search.trim().toLowerCase()),
    );
  const available = (d) =>
    d.content.filter((x) => x.status === "MATCHING" && matches(x)).slice(0, 3);
  return (
    <div className="homeview">
      <header className="homeheading">
        <h1>홈</h1>
        <SearchBox
          label="홈에서 검색"
          placeholder="심부름, 분실물, 게시글 검색"
          value={search}
          onChange={setSearch}
        />
      </header>
      <div className="homecolumns">
        <div className="homestream">
          <Section
            title={
              <>
                지금 핫한 심부름 <span aria-hidden="true">🔥</span>
              </>
            }
            to="/errands"
          >
            <Result state={errands}>
              {(d) =>
                available(d).length ? (
                  <FeaturedErrands items={available(d)} />
                ) : (
                  <Empty>모집 중인 심부름이 없어요.</Empty>
                )
              }
            </Result>
          </Section>
          <Section title="모집중인 심부름" to="/errands">
            <Result state={errands}>
              {(d) => {
                const items = d.content
                  .filter(
                    (x) =>
                      [
                        "MATCHING",
                        "MATCHED",
                        "IN_PROGRESS",
                        "COMPLETION_PENDING",
                        "CANCELLATION_PENDING",
                        "UNDER_REVIEW",
                      ].includes(x.status) && matches(x),
                  )
                  .slice(0, 3);
                return items.length ? (
                  <div className="offerlist">
                    {items.map((x) => (
                      <ErrandCard key={x.id} item={x} compact />
                    ))}
                  </div>
                ) : (
                  <Empty />
                );
              }}
            </Result>
          </Section>
          <Section title="분실물 · 습득물" to="/lost">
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
                  <Empty />
                );
              }}
            </Result>
          </Section>
          <Section title="현재 일어나는 일들 👀" to="/community">
            <div className="panel">
              <Result state={community}>
                {(d) =>
                  d.some(matches) ? (
                    d
                      .filter(matches)
                      .slice(0, 3)
                      .map((p) => <PostRow key={p.id} p={p} />)
                  ) : (
                    <Empty />
                  )
                }
              </Result>
            </div>
          </Section>
        </div>
        <aside className="homeaside">
          <div className="mycard">
            <div className="railprofile">
              <img src="/brand/logo.webp" alt="" />
              <div>
                <strong>{user.nickname}</strong>
                <small>{user.tier || "내 프로필"}</small>
              </div>
              <Link className="iconbtn" to="/me" aria-label="마이페이지 열기">
                <ChevronRight size={17} />
              </Link>
            </div>
            <Link className="balance" to="/me/points">
              <span>
                <Coins size={17} /> 내 포인트
              </span>
              <Result state={points}>
                {(p) => <b>{fmt(p.availableBalance)} P</b>}
              </Result>
            </Link>
          </div>
          <PosterGallery />
          <Section title="공지사항" to="/notices">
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
