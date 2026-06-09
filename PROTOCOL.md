# Wire Protocol (Bridge ⇄ Python)

JSON text frames over a WebSocket on `ws://127.0.0.1:17890` (loopback only).
Implemented identically in `bridge/src/server.ts` and the Python transport.

## Frames

| Direction | Frame |
|---|---|
| Python → Bridge | `{ "kind": "hello", "pythonSdk": "x.y.z", "apiVersion": "1.0.0" }` |
| Bridge → Python | `{ "kind": "welcome", "bridge": "x.y.z" }` |
| Python → Bridge | `{ "id": <int>, "kind": "call", "method": "<module>.<fn>", "args": [...] }` |
| Bridge → Python | `{ "id": <int>, "kind": "result", "value": <any> }` |
| Bridge → Python | `{ "id": <int>, "kind": "error", "error": "<message>" }` |
| Bridge → Python | `{ "kind": "event", "commandId": "<id>", "args": [...] }`  *(M4: context‑menu / command invocations)* |

`method` is `"<module>.<fn>"` where module ∈ `dataModel`, `ui`, `resources`,
`environment`, `commands` — the raw SDK modules (the internal
`DataModelModule_1_0_0` etc.). Example: `"dataModel.songGetTempo"`.

## bigint encoding (the important rule)

JSON has no bigint, but several SDK fields are `bigint` (`Handle.id`, `index`,
`receivingNote`, `rootNote`, `scaleIntervals`, …). On the wire a bigint is encoded
as a one‑key object: `{ "$b": "<decimal string>" }`.

- **Bridge (JS):** `bigint` is a distinct type, so (de)serialization is automatic
  and unambiguous (`marshal.ts` `encode`/`decode`).
- **Python:** Python can't tell a "bigint field" from a normal `int`, so the typed
  model layer must wrap bigint‑typed args/returns explicitly. **Until that layer
  exists, keep handles in wire form** (`{"id":{"$b":"…"}}`) and pass them back
  unchanged; only decode `{"$b":…}` for final display of scalar values.

## Method shapes

- **Sync getters** return a value directly → one `result` frame. *(M1 supports these.)*
- **Callback methods** (`…onResult/…onError` trailing args: `create*`, `delete*`,
  `deviceParameterGet/SetInternalValue`, `renderPreFxAudio`, `importIntoProject`,
  `showModalDialog`, …) → the Bridge supplies the callbacks and replies with a
  `result`/`error` frame keyed by `id`. *(Wired in M3 via the generated dispatch table.)*

## Lifecycle (M5/M6)

`hello`/`welcome` handshake → version check → heartbeat ping/pong → on disconnect
the Bridge unregisters that client's commands/menu actions.
