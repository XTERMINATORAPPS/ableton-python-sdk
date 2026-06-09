# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Test the modal webview round-trip: opens an HTML dialog in Live, returns what you type.

Run (Bridge running in Live):
    python modal_test.py
A dialog appears in Live. Type something, click OK -> Python prints it. Click Cancel -> empty string.
"""

from pathlib import Path

from ableton_extensions import connect
from ableton_extensions.framework import Ui

# Keep markup in its own file; load it next to this script.
HTML = (Path(__file__).parent / "modal_test.html").read_text(encoding="utf-8")

app = connect()
ui = Ui(app.transport)
print("Opening modal in Live - interact with it (it blocks until you close it)...")
result = ui.modal(HTML, 360, 200)
print("Dialog returned:", repr(result))
app.close()
