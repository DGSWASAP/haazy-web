import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ImagePlus, X } from "lucide-react";
import { useImageVisibility } from "./useImageVisibility";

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

export function SecureImage({ load, label, dimensions, download = false }) {
  const { ref, ready, reveal } = useImageVisibility(dimensions, {
    eager: !dimensions, waitForScroll: true,
  });
  const [url, set] = useState(""),
    [expanded, expand] = useState(false),
    [error, fail] = useState(false),
    [mismatch, ignoreSize] = useState(false),
    [attempt, retry] = useState(0);
  useEffect(() => {
    if (!ready) return;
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
  }, [attempt, ready]);
  return error ? (
    <span>
      <span role="alert">사진을 열 수 없어요.</span>
      <button
        type="button"
        aria-label={label + " 다시 불러오기"}
        onClick={() => {
          fail(false);
          ignoreSize(false);
          retry((n) => n + 1);
        }}
      >
        다시 불러오기
      </button>
    </span>
  ) : url || dimensions ? (
    <figure ref={ref}>
      <button
        className="photo-open"
        type="button"
        aria-label={label + (url ? " 크게 보기" : " 불러오는 중")}
        aria-disabled={!url || undefined}
        aria-haspopup="dialog"
        onFocus={reveal}
        onClick={() => url ? expand(true) : reveal()}
      >
        <img
          src={url || undefined}
          alt={url ? label : ""}
          className={dimensions && !mismatch ? "photo-space" : undefined}
          style={dimensions && {
            "--photo-width": dimensions.width + "px",
            "--photo-ratio": dimensions.width / dimensions.height,
          }}
          onLoad={({ currentTarget: img }) => {
            // Older clients may report a pre-rotation or otherwise stale size.
            if (dimensions && (img.naturalWidth !== dimensions.width || img.naturalHeight !== dimensions.height))
              ignoreSize(true);
          }}
          onError={() => {
            expand(false);
            set("");
            fail(true);
          }}
        />
      </button>
      {expanded && <PhotoViewer url={url} label={label} close={() => expand(false)} />}
      {download && (
        <a href={url || undefined} download="haazy-photo.jpg" style={url ? undefined : { visibility: "hidden" }}>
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
