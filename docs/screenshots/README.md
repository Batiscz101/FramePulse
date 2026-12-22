# Screenshots (placeholders)

This folder holds the screenshots referenced by the root `README.md`. The files below are **placeholders** — replace each with a real screenshot (exported from the running app/agent) before release.

| File | Description | Notes |
| --- | --- | --- |
| `home-dark.webp` | Your games — dark mode | Games library, search bar, dark theme (`#09090B` / `#121215`). No email address shown. |
| `home-light.webp` | Your games — light mode | Same library in light theme. |
| `add-game.webp` | Add game modal | Display name + optional process executable fields. No email address shown. |
| `session-detail.webp` | Session detail & hardware telemetry | AVG/MIN/MAX/1% low FPS, duration, resolution, window mode, comparison vs. previous session, notes. |
| `charts-fps-temp.jpg` | FPS over time & temperature charts | GPU & CPU temperature curves. |
| `charts-load.jpg` | GPU & CPU load chart | GPU & CPU load curves. |

**Deliberately not included:** an Account screenshot showing an email address (privacy — do not commit a real email).  
**Not listed as a recommended game example:** `rustyfiles` (it is only a test fixture in `pc-agent/tests/test_detection.py`).

Format guidance: `.webp` for UI screenshots, `.jpg` for photo-style chart screenshots. Keep file sizes small.
