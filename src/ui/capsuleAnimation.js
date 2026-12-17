import { advanceCapsules, launchCapsules } from "./capsulePhysics.js";

const progress = (ms, duration) => Math.max(0, Math.min(1, ms / duration));
const ease = t => t < 0.5 ? 4 * t ** 3 : 1 - 4 * (1 - t) ** 3;
const easeQuad = t => t < 0.5 ? 2 * t ** 2 : 1 - 2 * (1 - t) ** 2;
const easeOut = t => 1 - (1 - t) ** 3;

// Match the mobile keyframes, including spring overshoot past the last stop.
function interpolate(t, stops, values) {
  let i = 0;
  while (i < stops.length - 2 && t > stops[i + 1]) i++;
  const fraction = (t - stops[i]) / (stops[i + 1] - stops[i]);
  return values[i] + fraction * (values[i + 1] - values[i]);
}

function spring(seconds, stiffness, damping, mass) {
  const decay = damping / (2 * mass);
  const frequency = Math.sqrt(stiffness / mass - decay ** 2);
  const angle = seconds * frequency;
  return Math.exp(-decay * seconds) * (Math.cos(angle) + decay / frequency * Math.sin(angle));
}

function leverAngle(pull, elapsed) {
  const turn = Math.max(190, 520 * (1 - pull / 64));
  if (elapsed < turn) return pull + (52.35 - pull) * easeOut(elapsed / turn);
  if (elapsed < turn + 130) return 52.35 + 5.65 * easeQuad((elapsed - turn) / 130);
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
  const approach = interpolate(Math.min(0.45, t), [0, 0.28, 0.45], [0, 0.55, 1]);
  transform(node, positionCapsule({
    x: ball.x + (153.5 - ball.x) * approach,
    y: ball.y + (330 - ball.y) * approach,
    angle: ball.angle + 180 * approach,
  }));
  opacity(node, Math.max(0, interpolate(t, [0, 0.25, 0.4, 0.46], [1, 1, 0.42, 0])));
  opacity(chute, interpolate(t, [0, 0.16, 0.32, 0.78, 1], [0, 0.72, 1, 1, 0]));
  // SVG transforms use the capsule center, 20 units from the top-left.
  const x = 153.5 + interpolate(t, [0, 0.34, 0.7, 1], [0, 0, 3, 5]);
  const y = 383 + interpolate(t, [0, 0.18, 0.42, 0.72, 1], [-36, -24, -8, 2, 5]);
  const angle = interpolate(t, [0, 0.26, 0.58, 1], [-20, 8, 76, 136]);
  const scale = interpolate(t, [0, 0.22, 0.52, 0.82, 1], [0.78, 0.82, 0.94, 1.02, 1.04]);
  transform(chute, positionCapsule({ x, y, angle }) + " scale(" + scale + ")");
}

function bounceCapsule(node, elapsed) {
  const t = elapsed < 180 ? 0.34 * easeOut(elapsed / 180)
    : elapsed < 360 ? 0.34 + 0.34 * easeQuad((elapsed - 180) / 180)
    : 1 - 0.32 * spring((elapsed - 360) / 1000, 145, 12, 0.7);
  const x = 153.5 + interpolate(t, [0, 0.2, 0.62, 1], [0, 9, 36, 54]);
  const y = 404 + interpolate(t, [0, 0.24, 0.58, 0.8, 1], [0, -4, -2, 1, 0]);
  const angle = interpolate(t, [0, 0.22, 0.62, 1], [0, 52, 132, 150]);
  const scale = interpolate(t, [0, 0.2, 0.48, 1], [0.9, 1.08, 1.04, 1]);
  opacity(node, progress(t, 0.015));
  transform(node, positionCapsule({ x, y, angle }) + " scale(" + scale + ")");
}

function openCapsule(top, bottom, glow, elapsed) {
  const u = progress(elapsed - 110, 560) - 1;
  const t = elapsed < 110 ? 0.12 * easeQuad(elapsed / 110) : 1 + 0.88 * (2.35 * u ** 3 + 1.35 * u ** 2);
  // Each half rotates about the center of its own 40×20 box.
  transform(top, "translate(0 " + (-24 * t) + ") rotate(" + (-22 * t) + " 0 -10)");
  transform(bottom, "translate(0 " + (13 * t) + ") rotate(" + (12 * t) + " 0 10)");
  transform(glow, "scale(" + (0.6 + t * 1.1) + ")");
  opacity(glow, interpolate(t, [0, 0.12, 0.48, 1], [0, 0.9, 1, 0.35]));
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
