import { advanceCapsules, launchCapsules } from "./capsulePhysics.js";

const progress = (ms, duration) => Math.max(0, Math.min(1, ms / duration));
const ease = t => t < 0.5 ? 4 * t ** 3 : 1 - 4 * (1 - t) ** 3;
const easeOut = t => 1 - (1 - t) ** 3;

function spring(seconds, stiffness, damping, mass) {
  const decay = damping / (2 * mass);
  const frequency = Math.sqrt(stiffness / mass - decay ** 2);
  const angle = seconds * frequency;
  return Math.exp(-decay * seconds) * (Math.cos(angle) + decay / frequency * Math.sin(angle));
}

function leverAngle(pull, elapsed) {
  const turn = Math.max(190, 520 * (1 - pull / 64));
  if (elapsed < turn) return pull + (52.35 - pull) * easeOut(elapsed / turn);
  if (elapsed < turn + 130) return 52.35 + 5.65 * ease((elapsed - turn) / 130);
  return 58 * spring((elapsed - turn - 130) / 1000, 105, 9, 0.8);
}

const transform = (node, value) => node.setAttribute("transform", value);
const opacity = (node, value) => node.setAttribute("opacity", value);

export function positionLever(svg, pull) {
  transform(svg.querySelector(".lever"), "translate(217 376) rotate(" + (52.35 + pull) + ")");
}

export function positionCapsule({ x, y, angle }) {
  return "translate(" + x + " " + y + ") rotate(" + angle + ")";
}

function zoomCamera(camera, t) {
  // Keep the chute centered while moving from the full machine to 1.72×.
  camera.classList.toggle("zooming", t > 0.01);
  const zoom = 1 + t * 0.72;
  const x = 155 - zoom * (155 - 1.5 * t);
  const y = 227 - zoom * (227 + 166 * t);
  transform(camera, "translate(" + x + " " + y + ") scale(" + zoom + ")");
}

function dropCapsule(node, ball, chute, elapsed) {
  const t = progress(elapsed, 920) ** 3;
  const approach = Math.min(1, t / 0.45);
  transform(node, positionCapsule({
    x: ball.x + (153.5 - ball.x) * approach,
    y: ball.y + (330 - ball.y) * approach,
    angle: ball.angle + 180 * approach,
  }));
  opacity(node, 1 - progress(t - 0.25, 0.21));
  opacity(chute, progress(t, 0.32) * (1 - progress(t - 0.78, 0.22)));
  const x = 153.5 + 5 * progress(t - 0.34, 0.66);
  const y = 347 + 41 * (1 - (1 - t) ** 2);
  transform(chute, "translate(" + x + " " + y + ") rotate(" + (156 * t - 20) + ") scale(" + (0.78 + t * 0.26) + ")");
}

function bounceCapsule(node, elapsed) {
  const t = elapsed < 180 ? 0.34 * easeOut(elapsed / 180)
    : elapsed < 360 ? 0.34 + 0.34 * ease((elapsed - 180) / 180)
    : 1 - 0.32 * spring((elapsed - 360) / 1000, 145, 12, 0.7);
  const x = 153.5 + 54 * t;
  const y = 404 - Math.sin(t * Math.PI * 1.5) * 5 * (1 - t);
  const scale = 1 - 0.1 * (1 - t) + Math.sin(Math.PI * t) * 0.12;
  opacity(node, progress(t, 0.015));
  transform(node, "translate(" + x + " " + y + ") rotate(" + Math.min(150, t * 218) + ") scale(" + scale + ")");
}

function openCapsule(top, bottom, glow, elapsed) {
  const u = progress(elapsed - 110, 560) - 1;
  const t = elapsed < 110 ? 0.12 * ease(elapsed / 110) : 1 + 0.88 * (2.35 * u ** 3 + 1.35 * u ** 2);
  transform(top, "translate(0 " + (-24 * t) + ") rotate(" + (-22 * t) + ")");
  transform(bottom, "translate(0 " + (13 * t) + ") rotate(" + (12 * t) + ")");
  transform(glow, "scale(" + (0.6 + t * 1.1) + ")");
  opacity(glow, progress(t, 0.12) * (1 - 0.65 * progress(t - 0.48, 0.52)));
}

// Only animate the isolated SVG while a draw is active. No React render per
// frame, no timers left behind on route changes, and no simulation when idle.
export function animateDraw(svg, { seed, selected, pull, finish }, onEject) {
  const camera = svg.querySelector(".camera");
  const capsules = svg.querySelectorAll(".bowl-capsule");
  const chute = svg.querySelector(".chute-capsule");
  const ejected = svg.querySelector(".ejected-capsule");
  const [glow, top, bottom] = ejected.children;
  const balls = launchCapsules(seed);
  const start = performance.now();
  let frame, previous = 0, quiet = 0, dropAt, openAt;

  function tick(now) {
    const elapsed = Math.max(0, now - start);
    if (dropAt == null) {
      const delta = elapsed - previous;
      previous = elapsed;
      positionLever(svg, leverAngle(pull, elapsed));
      quiet = advanceCapsules(balls, seed, elapsed, delta) ? quiet + delta : 0;
      balls.forEach((ball, i) => transform(capsules[i], positionCapsule(ball)));
      // Keep the mobile app's maximum settling time but drop from the current
      // positions, without snapping all the balls back to their starting order.
      if (quiet >= 240 || elapsed >= 8360) dropAt = Math.min(elapsed, 8360);
    }
    if (dropAt != null) {
      const dropTime = elapsed - dropAt;
      const ejectTime = dropTime - 940;
      zoomCamera(camera, ease(progress(dropTime, 680)) - ease(progress(ejectTime - 400, 460)));
      dropCapsule(capsules[selected], balls[selected], chute, dropTime);
      if (ejectTime >= 0) {
        if (openAt == null) {
          openAt = dropAt + 940 + 1080;
          onEject();
        }
        bounceCapsule(ejected, ejectTime);
        if (elapsed >= openAt) openCapsule(top, bottom, glow, elapsed - openAt);
        if (elapsed >= openAt + 780) {
          finish();
          return;
        }
      }
    }
    frame = requestAnimationFrame(tick);
  }
  frame = requestAnimationFrame(tick);
  return {
    open() {
      if (openAt != null) openAt = Math.min(openAt, performance.now() - start);
    },
    stop() {
      cancelAnimationFrame(frame);
    },
  };
}
