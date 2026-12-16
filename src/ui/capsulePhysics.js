// haazy-app/app/features/random-matching.js (22502955), in the bowl's 310×310
// coordinate space. These are the mobile solver's resting centers and angles,
// so the browser can paint the idle machine without 420 settling iterations.
const colors = ["#679ef6", "#fff204", "#2cbe00", "#ff3939"];
export const capsules = [
  [207.367, 179.765, 25],
  [152.693, 286.020, -40],
  [177.883, 206.982, 66],
  [61.570, 226.383, -120],
  [239.664, 203.468, 5],
  [112.988, 281.401, 140],
  [228.895, 265.823, -75],
  [168.992, 167.905, 52],
  [253.517, 165.887, 170],
  [173.920, 247.491, -15],
  [97.740, 209.072, 85],
  [36.861, 194.858, -92],
  [137.897, 207.575, 30],
  [210.224, 230.528, 157],
  [128.834, 168.570, -35],
  [192.625, 282.775, 118],
  [279.718, 201.772, -145],
  [77.280, 263.175, 12],
  [133.742, 247.527, 73],
  [258.532, 238.805, -58],
].map(([x, y, angle], index) => ({
  x, y, angle,
  color: colors[index % colors.length],
  mass: 0.86 + noise(index * 5.83 + 41.2) * 0.28,
}));

function noise(seed) {
  const value = Math.sin(seed * 12.9898 + 78.233) * 43758.5453;
  return value - Math.floor(value);
}

export function launchCapsules(seed) {
  return capsules.map((item, index) => {
    const launch = seed + index * 83.17;
    const angle = noise(launch) * 2 * Math.PI;
    const speed = 230 + noise(launch + 1.9) * 330;
    return {
      ...item,
      vx: Math.cos(angle) * speed + (noise(launch + 2.8) - 0.5) * 180,
      vy: Math.sin(angle) * speed - 90 + (noise(launch + 3.7) - 0.5) * 150,
      spin: (noise(launch + 4.6) - 0.5) * 1500,
      burstOffset: noise(seed + index * 13.7) * 0.3,
      lastBurst: -1,
    };
  });
}

const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const angleDelta = (target, current) => target + 360 * Math.round((current - target) / 360) - current;

function move(ball, index, seed, time, dt, agitation, settle) {
  const target = capsules[index];
  const phase = seed * 0.00037;
  const swirl = seed % 2 === 0 ? 1 : -1;
  const dx = ball.x - (155 + Math.sin(time * 1.61 + phase) * 15);
  const dy = ball.y - (207 + Math.cos(time * 1.37 + phase) * 12);
  const radius = Math.max(1, Math.hypot(dx, dy));
  const lower = clamp((ball.y - 143) / 138, 0, 1);
  const jetX = 155 + Math.sin(time * 1.83 + phase) * 58;
  const jet = Math.max(0, 1 - Math.abs(ball.x - jetX) / 70);
  const lift = Math.max(0, Math.sin(time * (6.35 + (index % 5) * 0.19) + index * 2.399 + phase));
  const turbulenceX = Math.sin(time * 7.17 + index * 9.31 + phase) * 185 +
    Math.cos(time * 3.73 + index * 2.71 + phase * 1.7) * 125;
  const turbulenceY = Math.cos(time * 6.41 + index * 5.17 + phase * 1.3) * 170;
  const force = (420 + Math.sin(time * 1.49 + index * 0.17 + phase) * 115) * swirl / radius;
  const airX = (-dy * force + turbulenceX) * agitation;
  const airY = (dx * force * 0.82 + turbulenceY - lower * (255 + jet * (430 + lift ** 3 * 860))) * agitation;

  const burst = Math.floor((time + ball.burstOffset) * (5.2 + (index % 5) * 0.23));
  if (agitation > 0.16 && settle < 0.48 && burst !== ball.lastBurst) {
    const sample = seed + index * 37.1 + burst * 71.9;
    const angle = noise(sample) * Math.PI * 2;
    const strength = 24 + noise(sample + 1.7) * 72;
    ball.vx += Math.cos(angle) * strength * agitation;
    ball.vy += (Math.sin(angle) * strength - 18) * agitation;
    ball.spin += (noise(sample + 2.9) - 0.5) * 440 * agitation;
    ball.lastBurst = burst;
  }

  ball.vx += (airX + ((target.x - ball.x) * 12 - ball.vx * 7.2) * settle) * dt;
  ball.vy += (930 * (1 - settle) + airY + ((target.y - ball.y) * 12 - ball.vy * 7.2) * settle) * dt;
  ball.spin += (Math.sin(time * 9.1 + index * 4.73 + phase) * 290 * agitation +
    (angleDelta(target.angle, ball.angle) * 16 - ball.spin * 6.8) * settle) * dt;

  const drag = Math.exp(-(0.08 + (1 - agitation) * 0.22 + settle * 0.34) * dt);
  const scale = Math.min(drag, 1080 / Math.hypot(ball.vx, ball.vy));
  ball.vx *= scale;
  ball.vy *= scale;
  const spinDrag = Math.exp(-(0.22 + (1 - agitation) * 0.62 + settle * 0.42) * dt);
  ball.spin = clamp(ball.spin * spinDrag, -1500, 1500);
  ball.x += ball.vx * dt;
  ball.y += ball.vy * dt;
  ball.angle += ball.spin * dt;
}

function collide(a, b, agitation) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const distanceSquared = dx * dx + dy * dy;
  if (distanceSquared >= 40 * 40) return;
  const distance = Math.sqrt(distanceSquared);
  const nx = distance ? dx / distance : 1;
  const ny = distance ? dy / distance : 0;
  const invMass = 1 / a.mass + 1 / b.mass;
  const correction = Math.max(0, 40 - distance - 0.12) * 0.76 / invMass;
  a.x -= nx * correction / a.mass;
  a.y -= ny * correction / a.mass;
  b.x += nx * correction / b.mass;
  b.y += ny * correction / b.mass;

  const vx = b.vx - a.vx;
  const vy = b.vy - a.vy;
  const normal = vx * nx + vy * ny;
  if (normal >= 0) return;
  const impulse = -(1.18 + agitation * 0.44) * normal / invMass;
  const limit = impulse * (0.22 + (1 - agitation) * 0.42);
  const tangent = clamp((vx * ny - vy * nx) / invMass, -limit, limit);
  const ix = impulse * nx - tangent * ny;
  const iy = impulse * ny + tangent * nx;
  a.vx -= ix / a.mass;
  a.vy -= iy / a.mass;
  b.vx += ix / b.mass;
  b.vy += iy / b.mass;
  const spin = tangent * (180 / Math.PI) / 20 * 0.24;
  a.spin -= spin / a.mass;
  b.spin += spin / b.mass;
}

function contain(ball, agitation) {
  const dx = ball.x - 155;
  const dy = ball.y - 155;
  const distance = Math.hypot(dx, dy);
  if (distance <= 133.2) return;
  const nx = dx / distance;
  const ny = dy / distance;
  ball.x = 155 + nx * 133.2;
  ball.y = 155 + ny * 133.2;
  const normal = Math.max(0, ball.vx * nx + ball.vy * ny) * (1.2 + agitation * 0.34);
  const tangent = (ball.vy * nx - ball.vx * ny) * (0.18 + (1 - agitation) * 0.32);
  ball.vx -= normal * nx - tangent * ny;
  ball.vy -= normal * ny + tangent * nx;
  ball.spin += tangent * 0.11 + normal * ball.mass * 0.018;
}

// At most two 1/60 s steps per frame. The clock still advances after a slow
// frame, so resuming a background tab never queues a burst of physics work.
export function advanceCapsules(balls, seed, elapsed, delta) {
  const dt = Math.min(delta / 2000, 1 / 60);
  const agitation = (1 - clamp((elapsed - 2910) / 1050, 0, 1)) ** 2;
  const t = clamp((elapsed - 2910) / 1750, 0, 1);
  const settle = t < 0.5 ? 4 * t ** 3 : 1 - 4 * (1 - t) ** 3;
  for (const time of [elapsed / 1000 - dt, elapsed / 1000]) {
    balls.forEach((ball, index) => move(ball, index, seed, time, dt, agitation, settle));
    for (let pass = 0; pass < 4; pass++) {
      for (let i = 0; i < balls.length; i++) {
        for (let j = i + 1; j < balls.length; j++) collide(balls[i], balls[j], agitation);
      }
    }
    for (const ball of balls) contain(ball, agitation);
  }
  return settle >= 0.999 && balls.every((ball, index) => {
    const target = capsules[index];
    return Math.hypot(ball.vx, ball.vy) < 8 && Math.abs(ball.spin) < 24 &&
      Math.hypot(ball.x - target.x, ball.y - target.y) < 1.8 &&
      Math.abs(angleDelta(target.angle, ball.angle)) < 3;
  });
}
