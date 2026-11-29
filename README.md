# FramePulse

Personal game-performance telemetry. A quiet **Windows 10/11 tray agent** measures FPS via PresentMon and reads GPU/CPU temperatures & loads, stores sessions in **Neon (Postgres Data API + Neon Auth)**, and an **Expo / React Native mobile app** displays them as clean charts.

## What the project does

- **Multi-user accounts & privacy (Neon Auth + RLS)** – users register or sign in with email and password; PostgreSQL Row-Level Security ensures every user sees only their own games, sessions, and live status.
- **Automatic game detection** – checks visible windows every 2 seconds, ignores browsers, Discord, Steam, SignalRGB, etc., and confirms games via PresentMon frame output.
- **Non-intrusive measurement** – 2-second samples for charts; 5 s warm-up discarded; sessions under 15 s ignored.
- **Hardware telemetry** – tracks average FPS, 1% low (`min_fps`), peak FPS (`max_fps`), GPU temp/load, and CPU temp/max temp/load (via Core Temp & HWiNFO64 Shared Memory).
- **Offline queue & cache** – failed uploads stay in `outbox/` and retry automatically; mobile app caches data locally for offline viewing.
- **Mobile overview (CZ / EN)** – live telemetry modal, side-by-side GPU/CPU columns, session history, session comparison, and dark/light themes.

## Repository structure

- `pc-agent/` – Windows agent (Python + PresentMon + system tray)
- `m/` – Expo / React Native mobile app (Android / iOS)
- `neon/` – Neon Data API schema & RLS policies (`neon_schema.sql`)
- `build_agent.bat` – One-click standalone `FramePulseAgent.exe` build script
- `build_apk.bat` – One-click Android APK build script (EAS Build)

## Quick Start (End Users)

1. **Mobile App (`FramePulse-v1.2.0.apk`):** Install the APK, tap the **Account** icon in the top-right corner, and create an account with your **email and password**.
2. **PC Agent (`FramePulseAgent.exe`):** Run `FramePulseAgent.exe` (it creates `config.json` in AppData\Local\FramePulseAgent). Fill in the same `email` and `password` and restart the agent.
3. Launch any game — live FPS and GPU/CPU temperatures will appear automatically on your phone.

## Self-Hosting Your Own Neon Backend

1. Create a free project at https://neon.tech and enable **Data API** and **Neon Auth** (Email & Password).
2. Open the **Neon SQL Editor** and run the full contents of `neon/neon_schema.sql`.
3. Set your Data API URL in `pc-agent/config.json` (`neon_url`) and `m/.env.local` (`EXPO_PUBLIC_NEON_URL`).

## License

Published under the **MIT License**.
