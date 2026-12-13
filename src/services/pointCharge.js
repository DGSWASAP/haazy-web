// Preserve the app's idempotency key across reloads and tabs until a charge is confirmed.
export async function submitCharge({
  origin,
  admin,
  recipient,
  amount,
  current,
  submit,
}) {
  if (!navigator.locks || !crypto.subtle)
    throw Error(
      "이 브라우저에서는 충전 재시도 기록을 안전하게 보관할 수 없습니다.",
    );
  const tuple = JSON.stringify([
    origin,
    String(admin),
    String(recipient),
    amount,
  ]);
  const hash = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(tuple),
  );
  const key =
    "haazy.pending-charge." +
    Array.from(new Uint8Array(hash), (v) =>
      v.toString(16).padStart(2, "0"),
    ).join("");
  return navigator.locks.request(key, { ifAvailable: true }, async (lock) => {
    if (!lock) throw Error("같은 대상과 금액의 충전이 진행 중입니다.");
    if (!current()) throw Error("다시 로그인해주세요.");
    let stored;
    try {
      stored = localStorage.getItem(key);
    } catch {
      throw Error("재시도 기록을 읽을 수 없어 충전 요청을 보내지 않았어요. 브라우저 저장소를 확인해주세요.");
    }
    if (
      stored &&
      !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(stored)
    )
      throw Error("기존 충전 기록을 확인해주세요.");
    const id = stored || crypto.randomUUID();
    try {
      if (!stored) localStorage.setItem(key, id);
    } catch {
      throw Error("재시도 기록을 보관할 수 없어 충전 요청을 보내지 않았어요. 브라우저 저장소를 확인해주세요.");
    }
    await submit(id);
    // The server has confirmed the charge. Local cleanup can't undo it.
    if (current()) {
      try {
        if (localStorage.getItem(key) === id) localStorage.removeItem(key);
      } catch {
        return { cleanupFailed: true };
      }
    }
    return { cleanupFailed: false };
  });
}
