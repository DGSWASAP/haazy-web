import assert from "node:assert/strict";
import test from "node:test";
import { validateNewPassword } from "../src/constants/password.js";

test("new passwords accept the minimum length and exactly 72 UTF-8 bytes", () => {
  for (const password of ["Abcd123!", "Aa1!" + "z".repeat(68), "Aa1!zz" + "가".repeat(22)]) {
    assert.doesNotThrow(() => validateNewPassword(password));
  }
});

test("new passwords enforce composition, length and the UTF-8 byte limit", () => {
  for (const password of [null, "Ab1!xyz", "1234567!", "abcdefgh!", "abcdefgh1",
    "Aa1!" + "z".repeat(69), "Aa1!zzz" + "가".repeat(22), "Aa1!xxxx\uD800"]) {
    assert.throws(() => validateNewPassword(password));
  }
});
