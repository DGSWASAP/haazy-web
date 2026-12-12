import { REGEX } from "./regex.js";

export function validateNewPassword(newPassword) {
  let bytes = Infinity;
  if (typeof newPassword === "string") {
    try {
      bytes = encodeURIComponent(newPassword).replace(/%[0-9A-F]{2}/g, "x").length;
    } catch {
      // 잘못된 서로게이트 문자는 UTF-8 비밀번호로 전송하지 않는다.
    }
  }
  if (
    typeof newPassword !== "string" ||
    newPassword.length < 8 ||
    newPassword.length > 72 ||
    !REGEX.PASSWORD.test(newPassword) ||
    bytes > 72
  )
    throw new Error(
      "새 비밀번호는 영문·숫자·특수문자를 포함한 8~72자이며 UTF-8 72바이트 이하여야 합니다."
    );
}
