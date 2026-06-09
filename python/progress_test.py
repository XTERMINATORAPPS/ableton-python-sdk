# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Progress dialog round-trip (TEST.md plan G).

Opens a native progress bar inside Live, advances it 5 steps, then closes. Clicking Cancel
mid-run sets the `abort` event (delivered via the Bridge `__progress_cancelled__` event) and
the loop stops early.

Run the Bridge (`npm start` in bridge-app), then:  python progress_test.py
"""

import time

from ableton_extensions import connect


def work(update, abort):
    for i in range(5):
        if abort.is_set():
            print("  cancelled by user")
            return "cancelled"
        update(f"Step {i + 1}/5", (i + 1) * 20)
        print(f"  step {i + 1}/5")
        time.sleep(0.4)
    return "done"


def main() -> None:
    app = connect()
    try:
        result = app.ui.progress("Working...", work)
        print(f"progress finished: {result}")
    finally:
        app.close()


if __name__ == "__main__":
    main()
