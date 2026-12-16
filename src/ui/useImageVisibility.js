import { useLayoutEffect, useRef, useState } from "react";

const margin = 120;
const pending = new WeakMap();
let observer;

// Board lists can contain many items. Share one observer and unregister each
// target as soon as it comes into range or leaves the list.
function observe(target, reveal) {
  observer ??= new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) pending.get(entry.target)?.();
    }
  }, { rootMargin: `${margin}px 0px` });
  pending.set(target, reveal);
  observer.observe(target);
  return () => {
    pending.delete(target);
    observer.unobserve(target);
  };
}

export function useImageVisibility(source, { eager = false, layoutReady = true } = {}) {
  const ref = useRef(null);
  const [near, setNear] = useState(() => eager || typeof IntersectionObserver !== "function");
  const ready = !source || near;
  const reveal = () => {
    if (!ready) setNear(true);
  };

  useLayoutEffect(() => {
    const target = ref.current;
    if (ready || !target) return;
    if (eager) {
      setNear(true);
      return;
    }
    if (!layoutReady) return;
    // Start visible requests before paint, without waiting for the observer.
    const { top, bottom } = target.getBoundingClientRect();
    if (top < innerHeight + margin && bottom > -margin) {
      setNear(true);
      return;
    }
    return observe(target, reveal);
  }, [ready, layoutReady, eager]);

  return { ref, ready, reveal };
}
