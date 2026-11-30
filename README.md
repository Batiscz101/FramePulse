# FramePulse

Personal game-performance telemetry. A quiet **Windows 10/11 tray agent** measures FPS via
[PresentMon](https://github.com/GameTechDev/PresentMon) and GPU/CPU temperatures & loads, stores
sessions in **Neon (Postgres Data API + Neon Auth)**, and an **Expo / React Native** mobile app
displays them as clean, minimalist dark charts.

Current version: **1.3.0** (agent `pc-agent`, app `m`, schema `neon`).

<!--
  📸 Screenshots / demo:
  - docs/screenshots/agent-tray.png      – tray icon + status
  - docs/screenshots/games-list.png      – app: games list with real game icons
  - docs/screenshots/session-detail.png  – app: session detail + FPS chart
  - docs/screenshots/live-telemetry.png  – app: live "Právě hraji" modal
  Drop images into docs/screenshots/ and reference them here.
-->

## What the project does

- **Multi-user accounts & privacy (Neon Auth + RLS)** – users register or sign in with email and
  password; PostgreSQL Row-Level Security ensures every user sees only their own games, sessions,
  and live status.
- **Automatic game detection** – checks visible windows every 2 seconds, ignores browsers, Discord,
  Steam, SignalRGB, etc., and confirms games via PresentMon frame output.
- **Clean names (1.1.1)** – window titles and process names are sanitized with regexes (asterisks
  like `*`, extra spaces, `.exe`, `-Win64-Shipping`, launcher suffixes, technical/edition tags
  removed) before anything is stored.
- **Only real sessions (1.1.2)** – empty or too-short sessions (`min_session_seconds`, default 30 s)
  and sessions without valid FPS / active rendering are discarded; nothing without data is saved.
- **Non-intrusive measurement** – 2-second samples for charts; 5 s warm-up discarded.
- **Accurate FPS statistics (1.2.2)** – `avg_fps`, **1% low** (`low_1pct`, also `min_fps`), real
  **0.1% low** (`low_0_1pct`) computed directly from measured PresentMon frame times, peak
  `max_fps`, sent with every session; mobile summary, chart reference line and footer share one
  calculation (no aggregation/extreme contradictions), numeric `1% LOWS` value on the chart.
- **Real game icons (2.2.1)** – pc-agent extracts the icon from the `.exe` (Win32 + Pillow → PNG)
  and stores it in `games.icon`; the app renders it with a monogram / fallback.
- **Chart downsampling (3.1.1)** – backend `fps_samples_downsampled()` RPC reduces long sessions to
  ~100 points (min-preserved, extremes kept); app falls back to client-side reduction.
- **Unified formatting (2.2.2 / 2.2.3 / 2.3.1)** – consistent FPS/temp/percent/duration/time,
  relative time, `.exe`/path shortening, no truncation, unified `—` for missing data, separate
  DEMO / TEST handling, CS + EN.
- **Hardware telemetry** – GPU/CPU temp/load averages (and max temps); GPU/CPU charts.
- **Offline queue & cache** – failed uploads stay in `outbox/` and retry automatically; mobile app
  caches data locally for offline viewing.
- **Mobile overview (CZ / EN)** – live telemetry modal, side-by-side GPU/CPU columns, session
  history, session comparison, dark/light themes.

## Repository structure

```
FramePulse/
├─ pc-agent/            Windows agent (Python + PresentMon + system tray)   → pc-agent/README.md
│  ├─ framepulse_agent/   app code (naming, metrics, detection, icons, upload, supabase, tray)
│  ├─ tests/              unittest suite
│  ├─ tools/PresentMon.exe  downloaded by setup.bat / download_presentmon.py
│  ├─ build_exe.bat / FramePulseAgent.spec   standalone FramePulseAgent.exe (PyInstaller)
│  ├─ config.example.json   configuration template
│  └─ setup.bat / start_agent.bat / autostart.py
├─ m/                   Expo / React Native mobile app (Android / iOS)      → m/README.md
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
├─ build_agent.bat      one-click FramePulseAgent.exe build + install
├─ build_apk.bat        one-click Android APK build (EAS Build)
├─ build_exe.bat / FramePulseAgent.spec   (pc-agent) standalone build
├─ CHANGELOG.md         version history
├─ README.md            this file
├─ AGENTS.md            agent/contributor instructions
└─ LICENSE
```

## Quick Start (End Users)

1. **Mobile app** (`FramePulse-v1.3.0.apk`): install the APK, tap **Account** (top-right), create
   an account with your **email and password**.
2. **PC agent** (`FramePulseAgent.exe`): run it (it creates `config.json` in
   `%LOCALAPPDATA%\FramePulseAgent`, or next to the exe). Fill in the same `email` + `password` and
   restart. PresentMon needs ETW permission (Administrator **or** membership in **Performance Log
   Users**); see `pc-agent/README.md`.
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

- Versions are unified across `pc-agent/framepulse_agent/__init__.py`, `config.AGENT_VERSION`,
  `m/app.json`, `m/package.json`, `build_apk.bat`, artifact names and docs — see **CHANGELOG.md**.
- `.github/workflows/release.yml` builds **`FramePulseAgent.exe`** + **`FramePulse-vX.Y.Z.apk`**
  and publishes a GitHub Release; `.github/release.yml` groups changelog entries. Local helpers:
  root `build_agent.bat` / `build_apk.bat`.
- One-click local builds: `build_agent.bat` (agent exe), `build_apk.bat` (APK via EAS).

## Screenshots

Add screenshots under `docs/screenshots/` (agent tray, games list, session detail, live
telemetry) and reference them in the placeholder block at the top of this file.

## License

Published under the **MIT License**. See `LICENSE`.
