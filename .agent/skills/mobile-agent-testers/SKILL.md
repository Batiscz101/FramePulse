---
name: mobile-agent-testers
description: Kompletni kontrola funkci i vzhledu (UI/UX) PC agenta (pc-agent), mobilni aplikace (m) a kompatibility databaze Neon (Auth + RLS).
---

# Mobile & PC Agent Testers (Funkce + Vzhled)

Tento skill pouzij pro kompletni audit funkcionality i vizualni stranky projektu `C:\f`.

## 1. Kontrola funkci a backendu
- **PC agent (`C:\f\pc-agent`):** Spust `.venv\Scripts\python.exe -B -m unittest discover -s tests -t . -v`. Over prihlaseni pres Neon Auth (`email` + `password` -> `set-auth-jwt`), cteni senzoru GPU i CPU (Core Temp / HWiNFO64 vcetne `cpu_temp_max`), ignorovani `SignalRgb` a aktualnost `dist\FramePulseAgent.exe`.
- **Databaze Neon (`C:\f\neon\neon_schema.sql`):** Over shodu vsech sloupcu (`user_id`, `cpu_temp_max`, `cpu_temp`, `gpu_temp`, `timestamp_offset`) a pravidel Row-Level Security (`auth.user_id() = user_id`), aby kazdy uzivatel videl jen svoje hry.
- **Mobilni aplikace (`C:\f\m`):** Spust `npx.cmd tsc --noEmit` a `npx.cmd expo lint`. Over prihlasovani, registraci, odhlaseni, offline cache i obnovu dat.

## 2. Kontrola vzhledu a rozvrzeni (UI / UX audit)
- **Pretekani textu (Text Overflow):** Projdi vsechny komponenty v `m/src/components/` a obrazovky v `m/src/app/`. Zkontroluj, ze zadny text v radcich ani zahlavich karet nepreteka mimo okraj (pouziti `flex-1`, `shrink-0`, `flex-wrap`, `numberOfLines`).
- **Dvousloupcova telemetrie GPU | CPU:** Over spravne zarovnani sloupcu v `session-telemetry.tsx` a `live-session-modal.tsx` v cestine i anglictine.
- **Responzivita grafu:** Over, ze `fps-chart.tsx`, `temperature-chart.tsx` a `load-chart.tsx` meri sirku dynamicky pres `onLayout` a nevykresluji se pres okraj karty.
- **Konzistence motivu a prekladu:** Zkontroluj tmavy i svetly rezim (`theme.ts`) a kompletnost ceskych i anglickych klicu v `i18n.ts`.

## 3. Vystup auditu
- Vypis seznam nalezenych funkcnich i vizualnich problemu serazeny podle zavaznosti, navrhni nebo rovnou proved opravy a over, ze vsechny testy i TypeScript projdou ciste.
