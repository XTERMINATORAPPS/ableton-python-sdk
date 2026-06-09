# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Transaction context manager - group mutations into one undo step.

    with app.transaction():
        for t in tracks:
            t.create_midi_clip(0, 4)

Mutations made inside are buffered and flushed as a single `bridge.runTransaction` batch on exit
(the Bridge replays them inside Live's `withinTransaction`). Reads still execute immediately. You
cannot use a created object's handle inside the same transaction - read outside, write inside.
"""

from __future__ import annotations

from ._transport import Transport


class Transaction:
    def __init__(self, t: Transport) -> None:
        self._t = t

    def __enter__(self) -> "Transaction":
        self._t.begin_txn()
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is not None:
            self._t.abort_txn()
            return False
        self._t.end_txn()
        return False
