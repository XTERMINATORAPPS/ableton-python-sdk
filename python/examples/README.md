# Example extensions

Small, self-contained extensions you can run as-is. Each adds a right-click action in Live.

**Run one:** with Live open and the Bridge installed (`ableton-ext install-bridge`):

```
ableton-ext run examples/arp.py
```

Then right-click the relevant object in Live. Ctrl+C to stop.

| File | Right-click on | Action | Shows off |
|------|----------------|--------|-----------|
| `arp.py` | MIDI clip | Arpeggiate a chord into a 1/16 pattern | reading + generating notes |
| `chordify.py` | MIDI clip | Stack each note into an in-key triad | the Set's scale (`root_note` / `scale_intervals`) |
| `reverse.py` | MIDI clip | Mirror the notes in time | note timing math |
| `legato.py` | MIDI clip | Stretch each note to the next | note durations |
| `quantize.py` | MIDI clip | Snap starts to 1/16 (one undo) | `app.transaction()` |
| `colorize.py` | MIDI / audio clip | Random clip color | `clip.color`, one action on two scopes |
| `rename.py` | MIDI / audio clip | Rename via a popup dialog | `app.ui.modal` webview |

See also `../humanize.py` (humanize velocities + snap to scale) and `../demo.py` (scripting, no menu).

To ship any of these as a standalone `.ablx` (no Python needed by the user):

```
ableton-ext build examples/arp.py
```

## Dialogs -- no HTML needed

Ask for input in pure Python. No HTML, no JavaScript:

```python
name  = app.ui.prompt("Clip name", default=clip.name)   # text -> str or None
ok    = app.ui.confirm("Delete all clips?")              # yes/no -> bool
scale = app.ui.choose("Scale", ["Major", "Minor"])       # dropdown -> str or None
```

See `rename.py` -- it uses `app.ui.prompt` and contains no markup.

**Custom dialogs (advanced):** Live renders dialogs as HTML webviews. For a bespoke UI, pass raw HTML
to `app.ui.modal(html, w, h)` -- a `send(value)` function is injected for you (no `postMessage`
plumbing). Keep big markup in a `.html` file next to your script; `ableton-ext build` bundles sibling
`.html`/`.css` files automatically so they work packaged too.
