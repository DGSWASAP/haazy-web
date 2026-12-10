// The mobile board preserves fractional timestamps beyond Date.parse's millisecond precision.
export function chronologicalKey({ createdAt }) {
  if (typeof createdAt !== "string") return 0n;
  const fraction = /\.\d{3}(\d{1,6})(?=Z|[+-]\d{2}:?\d{2}|$)/i.exec(createdAt);
  const millis = Date.parse(
    fraction
      ? createdAt.replace(fraction[0], fraction[0].slice(0, 4))
      : createdAt,
  );
  return Number.isFinite(millis)
    ? BigInt(millis) * 1000000n + BigInt((fraction?.[1] || "").padEnd(6, "0"))
    : 0n;
}
export function mergedBoardPage(errands, found, page, size) {
  const rows = [
    ...errands.map((x) => ({ x, k: "errands" })),
    ...found.map((x) => ({ x, k: "lost" })),
  ];
  rows.sort((a, b) => Number(chronologicalKey(b.x) - chronologicalKey(a.x)));
  return {
    items: rows.slice(page * size, (page + 1) * size),
    more: rows.length > (page + 1) * size,
  };
}
