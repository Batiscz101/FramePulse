# FramePulse — mobile app

Expo (React Native + TypeScript) FPS telemetry. Minimalist dark design
inspired by Apple Health / Whoop / Linear. Version 1.3.0.

## Connect to Neon

Data is loaded from the same **Neon** project as `pc-agent` (PostgREST Data
API + Neon Auth). Copy the sample and fill in your Neon Data API URL:

```bash
cp .env.example .env.local   # Windows: copy .env.example .env.local
```

```dotenv
EXPO_PUBLIC_NEON_URL=https://<project-ref>.apirest.<region>.neon.tech/<db>/rest/v1
# optional:
EXPO_PUBLIC_NEON_API_KEY=<JWT; empty = anonymous Neon Auth JWT>
EXPO_PUBLIC_NEON_AUTH_URL=   # derived from EXPO_PUBLIC_NEON_URL when empty
```

`.env.local` is ignored by git. Without it the app uses a sample address and
shows a connection error. The tables are created by
[`neon/neon_schema.sql`](../neon/neon_schema.sql) in the Neon SQL Editor.

## Running

```bash
npm install
npx expo start
```

Then scan the QR code in the app **Expo Go** (Android/iOS). After changing
`.env.local`, restart the dev server.

## Screens

- `src/app/index.tsx` — list of games (real game icons, search, last average
  FPS + relative date, no-FPS / demo state).
- `src/app/game/[id].tsx` — game detail: day/session switching, unified
  Avg / Min / Max + 1% low / 0.1% low summary, interactive FPS chart with
  numeric `1% LOWS`, telemetry, session compare.
- `src/components/fps-chart.tsx` — `react-native-gifted-charts` with pointer
  tooltip + dashed `1% LOWS` reference (numeric value).
- `src/lib/telemetry-api.ts` — reading/writing data via Neon (PostgREST);
  backend chart downsampling (`fps_samples_downsampled`) + client fallback.
- `src/lib/format.ts` — unified metric/time formatting, relative time,
  `.exe`/path shortening.
- `src/lib/session-stats.ts` / `session-display.ts` — one calculation for
  summary, chart, comparison; no-FPS & demo/test states.
- `src/lib/i18n.ts` — Czech + English.

## Checks

```bash
npx tsc --noEmit   # typecheck
npx expo lint      # lint
npx expo-doctor    # check dependencies
```

## Build (EAS)

```bash
npx eas-cli build -p android --profile preview   # APK
# root helper: ../build_apk.bat
```
