export function unconfirmedPatch(error) {
  return Object.assign(error, { code: "UNCONFIRMED_PATCH" });
}

// Other fields may legitimately have changed on a second device. Compare
// only what this form actually sent, after request/response normalization.
export function confirmPatch(changes, saved) {
  if (Object.keys(changes).some((key) => changes[key] !== saved[key]))
    throw unconfirmedPatch(new Error("저장 결과가 입력과 달라요. 내용을 확인하고 다시 저장해주세요."));
  return saved;
}
