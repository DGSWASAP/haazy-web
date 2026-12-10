// Matches Java String.strip() used before the server stores and returns these fields.
const whitespace = String.raw`[\t-\r\u001c-\u0020\u1680\u2000-\u2006\u2008-\u200a\u2028\u2029\u205f\u3000]`;
const outerWhitespace = new RegExp(`^${whitespace}+|${whitespace}+$`, "g");

export function stripServerWhitespace(value) {
  return typeof value === "string" ? value.replace(outerWhitespace, "") : "";
}
