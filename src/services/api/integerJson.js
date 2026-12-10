import { parse, stringify } from "lossless-json";

export function parseIntegerJson(text) {
  return parse(text, undefined, {
    parseNumber(source) {
      const number = Number(source);
      return !Number.isSafeInteger(number) && /^\d+$/.test(source) ? source : number;
    },
  });
}

export const integerJson = { parse: parseIntegerJson, stringify };
