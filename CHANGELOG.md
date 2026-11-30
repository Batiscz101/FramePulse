# Changelog

All notable changes to FramePulse are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
versioning follows [Semantic Versioning](https://semver.org/). One version
number is shared across all components: `pc-agent` (`framepulse_agent.__version__`
and `config.AGENT_VERSION`), mobile app `m` (`app.json` `version`, `versionCode`,
`package.json` `version`), artifact names (`FramePulseAgent.exe`,
`FramePulse-vX.Y.Z.apk`) and release tags (`vX.Y.Z`). Re-run
`neon/neon_schema.sql` after upgrading.

## [1.3.0] – Unreleased

### Windows agent (`pc-agent`)

- **[1.1.1]** Clean window titles and game process names with regexes before
  saving: strip `*`/`★`, `™®©`, extra whitespace, `.exe`, `-Win64-Shipping` /
  `-Shipping`, launcher suffixes (`- Steam`, `- Epic`, …), technical brackets
  `(x64)`/`[DX12]`, trailing edition/status tags (`Demo`, `Beta`, `Benchmark`,
  `Trial`, `Remastered`, …) and edge separators.
- **[1.1.2]** Discard empty / too-short sessions and sessions without valid FPS
  or active rendering: require confirmed frames, `frame_count ≥ 1`, `avg_fps > 0`,
  `duration_seconds > 0`, `total_seconds ≥ min_session_seconds`; nothing without
  data is saved. `min_session_seconds` default raised **15 → 30 s**.
- **[1.2.2]** Compute real **1% low** (`low_1pct`, aliased to `min_fps`) and
  **0.1% low** (`low_0_1pct`) directly from measured PresentMon frame times
  (mean of worst 1% / 0.1% frame times, ≥1 frame), not just averages of time
  windows; send them with session stats.
- **[2.2.1]** Extract a real game icon from the running `.exe` (Win32
  `ExtractIconW` + Pillow → 32px PNG data URI); store in `games.icon`; backfill
  existing games; safe fallback when no icon.
- Added `framepulse_agent.icons`.
- `SessionRecord` / `create_session` carry `low_1pct`, `low_0_1pct`, `icon`.
- Version bumped to **1.3.0**; User-Agent uses `AGENT_VERSION`.

### Mobile app (`m`)

- **[2.1.1]** One source of truth (`sessionFpsStats` / `computeSessionStats`)
  for session summary (avg / min / max), FPS chart reference, footer and
  comparison; no contradiction between aggregation and extremes; min clamped;
  fixed incorrect `fpsChartNote`; accurate `chartFootnote`; `durationMinutes`
  no artificial minimum; **[2.3.1]** unified `formatDurationSeconds`.
- **[2.1.2]** Concrete numeric **`1% LOWS · N FPS`** on the dashed reference
  line (same value as summary; `low_1pct` preferred); label `1% LOWS`.
- **[2.2.1]** Real game icons in the list (`games.icon` → `<Image>`) with
  monogram fallback; `Game.iconUrl`.
- **[2.2.2]** `formatProcessName` (strip path, `.exe`, extra spaces),
  `shortenPath`, `truncateMiddle`, `formatRelativeDate`, `formatRelativeTime`
  (CZ+EN), `NO_VALUE` `—`; nothing truncated needlessly.
- **[2.2.3]** Unified no-FPS state (`hasValidFps`, `—`), separate
  **Demo / test** handling (`isDemoOrTestExecutable`, `demoTestBadge`);
  no-FPS items no longer rendered as `0 FPS`; comparison treats no-FPS as empty.
- **[2.3.1]** Unified metric/time formatting across views & day/session
  switching; `formatTempC` / `formatPercent` / `formatFps`, Czech weekday &
  genitive month names, `formatClockSeconds`, `formatDurationSeconds`; removed
  duplicated local formatters; `session-telemetry` uses i18n keys; fixed
  English `liveNow`, `compareTitle`, mixed-language strings.
- Chart cap **100** points; backend downsampling; `low_1pct`/`low_0_1pct`
  preferred over re-derivation.
- Version bumped to **1.3.0** (`versionCode` 4).

### Backend & database (`neon`)

- **[3.1.1]** `fps_samples_downsampled(p_session_id, p_max_points=100)`
  PostgREST RPC: ~100-point downsampling for long sessions, per-bucket minimum
  FPS kept, first/last + global min/max preserved; `grant execute`; app uses it
  with client-side fallback.
- `games.icon text`; `sessions.low_1pct`, `sessions.low_0_1pct`
  (numeric, nullable); comments; additive `alter table … if not exists`
  (idempotent).
- Schema/payload columns updated (`SESSIONS_COLUMNS`, `NUMERIC_COLUMNS`).

### Docs & releases

- **[4.3.1]** Reworked root `README.md`: overview, quick start (end users +
  development), structure, backend, screenshots placeholder; fixed `m/` vs app
  naming, `neon_schema.sql`, version 1.3.0; pc-agent `README` updates.
- **[4.3.2]** Unified **1.3.0** version + artifact names; `CHANGELOG.md`
  (Keep a Changelog); `.github/release.yml` changelog grouping; new
  `.github/workflows/release.yml` (build agent exe + APK, attach artifacts,
  publish GitHub Release on `v*` tags); `build_apk.bat` reads version from
  `m/app.json`; `app.json` `versionCode` integer; aligned artifact naming.

## [1.2.0]

- Neon Data API + Neon Auth (email/password), RLS per user; PostgREST client;
  anonymous JWT + token refresh; offline cache; live status; game facts +
  telemetry; session compare; i18n CZ/EN; dark/light; v1.2.0 build scripts.

## [1.1.0]

- Initial FramePulse: Windows PresentMon agent + Neon schema + Expo app.
