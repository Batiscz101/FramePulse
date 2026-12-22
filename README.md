# FramePulse

Personal game-performance telemetry. A quiet **Windows 11 background agent** (`pc-agent`)
captures frame times via **PresentMon** plus GPU/CPU temperature and load, stores sessions in
**Neon (PostgreSQL + Neon Auth)**, and an **Expo / React Native** Android companion app (`m`)
displays them as clean, minimalist dark charts.

Current version: **1.4.0** (agent `pc-agent`, app `m`, schema `neon`).

![Your games — dark mode](docs/screenshots/home-dark.jpg)

## What the project does

- **Windows background agent (`pc-agent`)** — runs headless (no console window, system-tray icon),
  checks visible windows every 2 seconds, confirms games via PresentMon frame output, measures
  FPS and hardware telemetry, and uploads sessions to Neon. PresentMon needs ETW permission
  (Administrator **or** membership in the **Performance Log Users** group).
- **Frame times via PresentMon** — 2-second samples for charts; a 5-second warm-up is discarded;
  `avg_fps`, `max_fps` (best 2 s sample), real **1% low** (`low_1pct`) and **0.1% low**
  (`low_0_1pct`) computed directly from measured PresentMon frame times.
- **Hardware telemetry** — GPU & CPU temperature averages/maxima and GPU & CPU load averages,
  sampled per frame and stored in `fps_samples`; thermal-throttling detection on the session.
- **Neon PostgreSQL sync** — sessions, games, FPS samples and live status are written to Neon
  (PostgREST Data API + Neon Auth, Row-Level Security per user). Failed uploads wait in an
  `outbox/` queue and retry automatically.
- **Android companion app (`m`)** — Expo / React Native app (`FramePulse-v1.4.0.apk`) that shows
  your games, sessions and charts, synced from the same Neon project.

## Features (from the UI)

- **Your games library** — light/dark mode, English/Czech toggle, search, real game icons with
  monogram fallback, last average FPS + relative date per game.
- **Add game** — modal with a display name and an optional process executable (`.exe`).
- **Session detail** — AVG / MIN / MAX / 1% low FPS, duration, resolution, window mode,
  graphics API, comparison vs. the previous session, and user notes.
- **PresentMon summary/chart notes** — one shared calculation for summary, chart reference line
  and footer (no aggregation/extreme contradictions); numeric `1% LOWS` value on the chart.
- **Charts** — FPS over time, GPU & CPU temperature, and GPU & CPU load charts
  (`react-native-gifted-charts`), with backend downsampling (`fps_samples_downsampled`) and a
  client-side fallback.
- **Zero-FPS session notes** — sessions without valid FPS are recorded with a note rather than
  shown as `0 FPS`.

## v1.4.0 changes

- **`strict_known_games`** — when enabled, only known processes are measured; unknown games are
  blocked (offline-friendly allow-list behavior).
- **`known_games.json` cache with offline fallback** — the agent caches known games and can
  resolve them without a Neon round-trip when offline.
- **`normalize_exe` matching** — process-executable matching normalizes `.exe`, case and
  launcher suffixes so the same game is recognized across launches.
- **Hidden games (`is_hidden`)** — games can be marked hidden (not a game / ignore) and are
  excluded from the default list; new `is_hidden` column + index in Neon.
- **Zero-FPS session notes** — sessions without valid FPS get a note instead of `0 FPS`.
- **Neon schema additions** — `games.is_hidden`, `sessions.thermal_throttling`,
  `sessions.thermal_throttling_reason`, plus the matching `alter table … add column if not exists`
  additive updates for existing installs.
- **238 passing unit tests** — `pc-agent/tests/` unittest suite (`-v`).
- **`FramePulse-v1.4.0.apk`** — Android release artifact built via EAS.

## Repository structure

```
FramePulse/
├─ pc-agent/            Windows agent (Python + PresentMon + system tray)   → pc-agent/README.md
│  ├─ framepulse_agent/   app code (naming, metrics, detection, icons, upload, supabase, tray)
│  ├─ tests/              unittest suite (238 passing tests)
│  ├─ tools/PresentMon.exe  downloaded by setup.bat / download_presentmon.py
│  ├─ build_exe.bat / FramePulseAgent.spec   standalone FramePulseAgent.exe (PyInstaller)
│  ├─ config.example.json   configuration template
│  └─ setup.bat / start_agent.bat / autostart.py
├─ m/                   Expo / React Native mobile app (Android)            → m/README.md
│  ├─ src/app/            Expo Router screens (games list, session detail, connection)
│  ├─ src/components/     charts (react-native-gifted-charts), cards, modals
│  ├─ src/lib/            formatting, i18n, session-stats, Neon/PostgREST client
│  └─ app.json / eas.json / package.json
├─ neon/
│  └─ neon_schema.sql   Neon Data API schema, RLS, grants, downsampling RPC (run in SQL Editor)
├─ .github/
│  ├─ workflows/release.yml   unified release workflow
│  ├─ release.yml             changelog grouping
│  └─ ISSUE_TEMPLATE/
├─ docs/
│  └─ screenshots/      UI screenshots (placeholders; see docs/screenshots/README.md)
├─ build_agent.bat      one-click FramePulseAgent.exe build + install
├─ build_apk.bat        one-click Android APK build (EAS Build)
├─ CHANGELOG.md         version history
├─ README.md            this file
├─ AGENTS.md            agent/contributor instructions
└─ LICENSE
```

## Quick Start (End Users)

1. **Mobile app** (`FramePulse-v1.4.0.apk`): install the APK, tap **Account** (top-right), create
   an account with your **email and password**.
2. **PC agent** (`FramePulseAgent.exe`): run it (it creates `config.json` in
   `%LOCALAPPDATA%\FramePulseAgent`, or next to the exe). Fill in the same `email` + `password`
   and restart. PresentMon needs ETW permission (Administrator **or** membership in **Performance
   Log Users**); see `pc-agent/README.md`.
3. Launch any game — live FPS and GPU/CPU temperatures appear automatically on your phone.

## Quick Start (Development)

### PC agent (`pc-agent/`, Windows 11 + Python 3.10+)

```bat
cd pc-agent
setup.bat                                  :: venv + deps + PresentMon download
.venv\Scripts\python.exe -m framepulse_agent --debug
```

```bat
:: tests
.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
.venv\Scripts\python.exe -m compileall -q framepulse_agent tests
:: standalone exe
build_exe.bat                              :: or root build_agent.bat
```

### Mobile app (`m/`, Node + Expo SDK 58, npm — no Bun lockfile)

```bash
cd m
cp .env.example .env.local                 # set EXPO_PUBLIC_NEON_URL
npm install
npx expo start                             # Expo Go / QR
npx tsc --noEmit                           # typecheck
npx expo lint                              # lint
npx expo-doctor                            # dependency/config checks
npx expo export --platform android         # verify native bundle
```

### Backend (`neon/`)

1. Create a free project at https://neon.tech and enable **Data API** + **Neon Auth**
   (Email & Password).
2. In the **Neon SQL Editor**, run the full contents of `neon/neon_schema.sql` (idempotent;
   re-runnable; re-run after upgrades to add new columns/RPC).
3. Point the agent + app at your Data API URL: `pc-agent/config.json` `neon_url` and
   `m/.env.local` `EXPO_PUBLIC_NEON_URL` (same `https://ep-….apirest…/neondb/rest/v1`).

## Releases

- Versions are unified across `pc-agent/framepulse_agent/__init__.py`,
  `pc-agent/framepulse_agent/config.AGENT_VERSION`, `m/app.json`, `m/package.json`,
  `build_apk.bat`, artifact names and docs — see **CHANGELOG.md**.
- `.github/workflows/release.yml` builds **`FramePulseAgent.exe`** +
  **`FramePulse-vX.Y.Z.apk`** and publishes a GitHub Release; `.github/release.yml` groups
  changelog entries. Local helpers: root `build_agent.bat` (agent exe) / `build_apk.bat` (APK).

## Screenshots

Screenshots live under `docs/screenshots/` as placeholders (see `docs/screenshots/README.md`):
`home-dark.jpg`, `home-light.jpg`, `add-game.jpg`, `session-detail.jpg`,
`charts-fps-temp.jpg`, `charts-load.jpg`. Replace each with a real screenshot before release.

## License

Published under the **MIT License**. See `LICENSE`.

![Home - light mode](docs/screenshots/home-light.jpg)
![Add game](docs/screenshots/add-game.jpg)
![Session detail](docs/screenshots/session-detail.jpg)
![FPS and temperature charts](docs/screenshots/charts-fps-temp.jpg)
![CPU/GPU load charts](docs/screenshots/charts-load.jpg)
