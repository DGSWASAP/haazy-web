import test from "node:test";
import assert from "node:assert/strict";
import { advanceCapsules, capsules, launchCapsules } from "../src/ui/capsulePhysics.js";

test("the capsule machine starts at rest and runs each draw independently", () => {
  const idle = structuredClone(capsules);
  const balls = launchCapsules(100);
  assert.equal(balls.length, 20);
  assert.equal(new Set(balls.map(ball => ball.color)).size, 4);
  assert.deepEqual(balls, launchCapsules(100));
  assert.notDeepEqual(balls, launchCapsules(101));
  advanceCapsules(balls, 100, 16, 16);
  assert.notDeepEqual(balls, launchCapsules(100));
  assert.deepEqual(capsules, idle);
});

test("collisions stay inside the bowl at different frame rates and after a background pause", () => {
  for (const fps of [30, 60, 120]) {
    const balls = launchCapsules(fps);
    let highest = Infinity;
    const step = 1000 / fps;
    for (let t = step; t < 8400; t += step) {
      advanceCapsules(balls, fps, t, step);
      for (const ball of balls) {
        assert.ok(Math.hypot(ball.x - 155, ball.y - 155) <= 133.201);
        assert.ok(Number.isFinite(ball.angle));
        highest = Math.min(highest, ball.y);
      }
    }
    assert.ok(highest < 100);
    advanceCapsules(balls, fps, 31000, 22600);
    assert.ok(balls.every(ball => Math.hypot(ball.x - 155, ball.y - 155) <= 133.201));
  }
});
