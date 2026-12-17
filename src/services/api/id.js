export function positiveId(value) {
  const id = String(value);
  if (
    !["string", "number"].includes(typeof value) ||
    (typeof value === "number" && !Number.isSafeInteger(value)) ||
    !/^[1-9]\d{0,18}$/.test(id) ||
    (id.length === 19 && id > "9223372036854775807")
  )
    throw new Error("대상 정보를 확인해주세요.");
  return id;
}

// Optional byline metadata must never produce a guessed member link.
export function optionalId(value) {
  if (value == null) return null;
  try {
    return positiveId(value);
  } catch {
    return null;
  }
}
