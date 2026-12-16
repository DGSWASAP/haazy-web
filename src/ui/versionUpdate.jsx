import React, { useEffect, useState } from "react";

const current = document.querySelector('meta[name="haazy-version"]')?.content;

export function VersionUpdate() {
  const [available, setAvailable] = useState(false);
  useEffect(() => {
    if (!current || available) return;
    let lastCheck = 0;
    let pending;
    async function check() {
      // Reuse the initial document on a fresh load and coalesce tab resume events.
      if (document.hidden || pending || performance.now() - lastCheck < 30_000) return;
      lastCheck = performance.now();
      const controller = new AbortController();
      pending = controller;
      const timeout = setTimeout(() => controller.abort(), 10_000);
      try {
        const response = await fetch("/version.json", {
          cache: "no-store",
          credentials: "omit",
          referrerPolicy: "no-referrer",
          signal: controller.signal,
        });
        if (!response.ok) return;
        const { version } = await response.json();
        if (controller.signal.aborted || typeof version !== "string" || !/^[a-f0-9]{64}$/.test(version)) return;
        if (version !== current) setAvailable(true);
      } catch {
        // A failed version check must not interrupt the current page. Retry later.
      } finally {
        clearTimeout(timeout);
        pending = undefined;
      }
    }

    check();
    const timer = setInterval(check, 60_000);
    document.addEventListener("visibilitychange", check);
    window.addEventListener("pageshow", check);
    window.addEventListener("focus", check);
    return () => {
      clearInterval(timer);
      pending?.abort();
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("pageshow", check);
      window.removeEventListener("focus", check);
    };
  }, [available]);

  if (!available) return null;
  return (
    <button
      type="button"
      className="version-update"
      aria-label="새 버전 적용"
      onClick={() => {
        if (window.confirm("새 버전으로 새로고침할까요?\n작성 중인 내용과 선택한 사진은 사라져요."))
          window.location.reload();
      }}
    >
      새 버전
    </button>
  );
}
