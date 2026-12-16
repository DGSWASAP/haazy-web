import React, { useLayoutEffect, useRef, useState } from "react";
import { capsules } from "./capsulePhysics";
import { animateDraw, positionCapsule, positionLever } from "./capsuleAnimation";

function Capsule({ color, opening = false }) {
  return (
    <>
      {opening && <rect x="-25" y="-3" width="50" height="5" rx="2.5" fill="#fff18b" fillOpacity=".88" stroke="none" opacity="0" />}
      <path d="M-20 0a20 20 0 0 1 40 0Z" fill="#d9d9d9" fillOpacity={opening ? 0.52 : 0.2} strokeOpacity=".75" />
      <path d="M-20 0a20 20 0 0 0 40 0Z" fill={color} strokeOpacity=".55" />
    </>
  );
}

export function CapsuleMachine({ animation, checking, disabled, reducedMotion, draw }) {
  const svg = useRef(null);
  const drag = useRef(null);
  const motion = useRef(null);
  const [ejected, setEjected] = useState(false);

  useLayoutEffect(() => {
    if (checking) {
      setEjected(false);
      return;
    }
    if (!animation) {
      positionLever(svg.current, 0);
      setEjected(false);
      return;
    }
    if (reducedMotion) {
      animation.finish();
      return;
    }
    const run = animateDraw(svg.current, animation, () => setEjected(true));
    motion.current = run;
    return () => {
      run.stop();
      motion.current = null;
    };
  }, [animation, checking, reducedMotion]);

  function pull(event) {
    const start = drag.current;
    if (!start || start.id !== event.pointerId || disabled) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    start.cancel = (Math.abs(dx) > 8 || Math.abs(dy) > 8) && dy < 8;
    start.angle = Math.min(52.35, Math.max(0, dy * 0.8 - dx * 0.16));
    if (!reducedMotion) positionLever(svg.current, start.cancel ? 0 : start.angle);
    return start;
  }

  function release(event) {
    const gesture = pull(event);
    if (!gesture || event.clientY - gesture.y < 8) return;
    // Touch drags may not generate a click. Keep ordinary taps and keyboard
    // activation on the button's click path and consume a drag only once.
    gesture.handled = true;
    draw(gesture.angle);
  }

  function cancel() {
    drag.current = null;
    if (!disabled) positionLever(svg.current, 0);
  }

  return (
    <div className="capsule-machine">
      <svg
        ref={svg}
        key={animation ? "drawing" : "idle"}
        viewBox="-24 -8 358 470"
        aria-hidden={!ejected}
      >
        <defs>
          <clipPath id="chute-opening">
            <path d="M130 423v-36a23.5 23.5 0 0 1 47 0v36Z" />
          </clipPath>
          <radialGradient id="bowl-glass" cx="35%" cy="28%" r="75%">
            <stop stopColor="#fff" stopOpacity=".16" />
            <stop offset=".83" stopColor="#fff" stopOpacity=".1" />
            <stop offset="1" stopColor="#fff" stopOpacity=".2" />
          </radialGradient>
        </defs>
        <g className="camera">
          <circle cx="155" cy="155" r="154" fill="url(#bowl-glass)" stroke="#ffffff45" />
          {capsules.map((ball, index) => (
            <g key={index} className="bowl-capsule" transform={positionCapsule(ball)}>
              <Capsule color={ball.color} />
            </g>
          ))}
          <g className="lever" transform="translate(217 376) rotate(52.35)">
            <path d="M-7.5 0v-79h14V0Z" fill="#8b8b8b" />
            <circle cy="-86" r="12.5" fill="#ff3131" />
          </g>
          <path d="M67 283.5c72.355 31.678 109.628 30.723 171 0v155H67Z" fill="#e6e6e6" />
          <g clipPath="url(#chute-opening)">
            <rect x="130" y="363" width="47" height="60" fill="#6d6d6d" />
            {animation && (
              <g className="chute-capsule" opacity="0">
                <Capsule color={capsules[animation.selected].color} />
              </g>
            )}
          </g>
          <rect x="122" y="422" width="66" height="5" fill="#575757" />
          {animation && (
            <g
              className="ejected-capsule"
              opacity="0"
              stroke="#fff"
              strokeWidth=".7"
              role={ejected ? "button" : undefined}
              tabIndex={ejected ? 0 : undefined}
              aria-label="캡슐 열기"
              onClick={() => motion.current?.open()}
              onKeyDown={event => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  motion.current?.open();
                }
              }}
            >
              <Capsule opening color={capsules[animation.selected].color} />
            </g>
          )}
        </g>
      </svg>
      <button
        type="button"
        className="capsule-lever"
        aria-label="레버 당기기"
        disabled={disabled}
        onPointerDown={event => {
          if (!event.isPrimary || event.button !== 0) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, angle: 0 };
        }}
        onPointerMove={pull}
        onPointerUp={release}
        onPointerCancel={event => {
          if (drag.current?.id === event.pointerId) cancel();
        }}
        onClick={event => {
          const gesture = event.detail === 0 ? null : drag.current;
          drag.current = null;
          if (gesture?.handled) return;
          if (gesture?.cancel) cancel();
          else draw(gesture?.angle ?? 0);
        }}
      />
    </div>
  );
}
