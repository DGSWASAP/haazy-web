import { useLayoutEffect, useRef, useState } from "react";

const margin = 120;
const pending = new WeakMap();
let observer;

// Share an observer across lists and chat history. Stop observing each target
// as soon as it comes into range or leaves the screen.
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

export function useImageVisibility(source, { eager = false, layoutReady = true, waitForScroll = false } = {}) {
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
    // A conversation scrolls to its latest message in a parent layout effect.
    // Let the observer see the final position and the nested scroll clip.
    if (waitForScroll) return observe(target, reveal);
    // Start visible requests before paint, without waiting for the observer.
    const { top, bottom } = target.getBoundingClientRect();
    if (top < innerHeight + margin && bottom > -margin) {
      setNear(true);
      return;
    }
    return observe(target, reveal);
  }, [ready, layoutReady, eager, waitForScroll]);

  return { ref, ready, reveal };
}
