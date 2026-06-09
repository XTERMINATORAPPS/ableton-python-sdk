// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// bigint <-> wire form `{ "$b": "<decimal>" }` so JSON can carry Handle ids.

export function encode(value: unknown): unknown {
  if (typeof value === "bigint") return { $b: value.toString() };
  if (Array.isArray(value)) return value.map(encode);
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const k of Object.keys(value as Record<string, unknown>)) {
      out[k] = encode((value as Record<string, unknown>)[k]);
    }
    return out;
  }
  return value;
}

export function decode(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(decode);
  if (value && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    const keys = Object.keys(obj);
    if (keys.length === 1 && keys[0] === "$b" && typeof obj.$b === "string") {
      return BigInt(obj.$b);
    }
    const out: Record<string, unknown> = {};
    for (const k of keys) out[k] = decode(obj[k]);
    return out;
  }
  return value;
}
