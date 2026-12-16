import test from "node:test";
import assert from "node:assert/strict";
import { animateDraw } from "../src/ui/capsuleAnimation.js";
import { capsules } from "../src/ui/capsulePhysics.js";

function draw(t) {
  let now = 0, frame;
  t.mock.method(performance, "now", () => now);
  globalThis.requestAnimationFrame = fn => (frame = fn);
  globalThis.cancelAnimationFrame = fn => {
    assert.equal(frame, fn);
    frame = undefined;
  };
  t.after(() => {
    delete globalThis.requestAnimationFrame;
    delete globalThis.cancelAnimationFrame;
  });

  const element = () => ({
    setAttribute(name, value) { this[name] = value; },
    classList: { toggle() {} },
  });
  const bowl = capsules.map(element);
  const lever = element(), camera = element(), chute = element();
  const glow = element(), top = element(), bottom = element();
  const ejected = { ...element(), children: [glow, top, bottom] };
  const groups = { ".lever": lever, ".camera": camera, ".chute-capsule": chute, ".ejected-capsule": ejected };
  const svg = { querySelector: name => groups[name], querySelectorAll: () => bowl };
  const events = [];
  const animation = animateDraw(svg, {
    selected: 0, seed: 42, pull: 0, finish: () => events.push("finish"),
  }, () => events.push("eject"));

  function tick(time) {
    const callback = frame;
    frame = undefined;
    now = time;
    callback(time);
  }
  return { ...animation, tick, events, idle: () => !frame, lever, camera, ball: bowl[0], chute, ejected, glow, top, bottom };
}

function close(actual, expected) {
  assert.ok(Math.abs(actual - expected) < 1e-6, `${actual} ≠ ${expected}`);
}

function pose(node, ...expected) {
  const values = node.transform.match(/-?[\d.]+(?:e-?\d+)?/g).map(Number);
  assert.equal(values.length, expected.length);
  expected.forEach((value, index) => close(values[index], value));
}

// A long background pause reaches the maximum settling time deterministically.
const drop = 8360;
const eject = drop + 940;

test("the lever, chute, bounce and split follow the mobile keyframes", t => {
  const d = draw(t);
  d.tick(520 + 130 / 4);
  pose(d.lever, 217, 376, 105.40625);
  d.tick(drop);
  d.tick(drop + 920 * Math.cbrt(0.16));
  close(d.chute.opacity, 0.72);
  d.tick(drop + 920 * Math.cbrt(0.4));
  close(d.ball.opacity, 0.42);
  d.tick(drop + 920 * Math.cbrt(0.52));
  close(d.ball.opacity, 0);
  pose(d.camera, 155 - 1.72 * 153.5, 227 - 1.72 * 393, 1.72);
  pose(d.chute, 155, 378 + 1 / 3, 63.25, 0.94);
  d.tick(eject);
  close(d.chute.opacity, 0);
  assert.deepEqual(d.events, ["eject"]);
  const open = eject + 225;
  d.tick(open);
  pose(d.ejected, 174.232142857, 400.838235294, 84.5, 1.053928571);
  d.open();
  d.tick(open + 27.5);
  close(d.glow.opacity, 0.1125);
  d.open();
  d.tick(open + 110);
  close(d.glow.opacity, 0.9);
  d.tick(open + 670);
  pose(d.top, 0, -24, -22, 0, -10);
  pose(d.bottom, 0, 13, 12, 0, 10);
  close(d.glow.opacity, 0.35);
  d.tick(open + 780);
  assert.deepEqual(d.events, ["eject", "finish"]);
  assert.ok(d.idle());
});

test("early input is ignored and the capsule opens automatically after ejection", t => {
  const d = draw(t);
  d.open();
  d.tick(drop);
  d.tick(eject);
  d.tick(eject + 1079);
  assert.equal(d.glow.transform, undefined);
  pose(d.camera, 0, 0, 1);
  d.tick(eject + 1080 + 780);
  assert.deepEqual(d.events, ["eject", "finish"]);
  assert.ok(d.idle());
});

test("stopping during a draw cancels the next frame without revealing a result", t => {
  const d = draw(t);
  d.tick(drop);
  d.stop();
  assert.ok(d.idle());
  assert.deepEqual(d.events, []);
});
