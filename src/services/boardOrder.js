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
  // Parse each timestamp once. Stable sorting keeps errands first on exact ties.
  const rows = [
    ...errands.map((x) => ({ x, k: "errands", time: chronologicalKey(x) })),
    ...found.map((x) => ({ x, k: "lost", time: chronologicalKey(x) })),
  ];
  rows.sort((a, b) => Number(b.time - a.time));
  return {
    items: rows.slice(page * size, (page + 1) * size).map(({ x, k }) => ({ x, k })),
    more: rows.length > (page + 1) * size,
  };
}
