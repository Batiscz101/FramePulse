/** Per-session statistics used by the session comparison (v1.2.0). */

import type { FpsSample, GameSession } from '@/types/telemetry';

export type SessionStats = {
  avgFps: number;
  /** 1% low as stored in the database (the PC agent reports the 1% low as `min_fps` / `low_1pct`). */
  low1: number;
  /** 0.1% low, computed from the session samples when available. */
  low01: number | null;
  /** Average frame time in ms (`1000 / avg_fps`). */
  frameTimeMs: number | null;
  gpuTempAvg: number | null;
  gpuTempMax: number | null;
  gpuLoadAvg: number | null;
  cpuTempAvg: number | null;
  cpuLoadAvg: number | null;
};

/**
 * Approximates the 0.1% low: the average of the worst 0.1 % of frame times,
 * converted back to FPS (the same definition as the 1% low in the PC agent).
 */
export function computeZeroPointOneLows(samples: FpsSample[]): number | null {
  if (samples.length === 0) return null;

  const frameTimes = samples
    .map((sample) => (sample.fps > 0 ? 1000 / sample.fps : 0))
    .sort((a, b) => b - a);
  const count = Math.max(1, Math.ceil(frameTimes.length * 0.001));

  let total = 0;
  for (let index = 0; index < count; index += 1) total += frameTimes[index];

  const meanFrameTime = total / count;
  if (!(meanFrameTime > 0)) return null;
  return 1000 / meanFrameTime;
}

export function computeSessionStats(
  session: GameSession,
  samples: FpsSample[] | null,
): SessionStats {
  return {
    avgFps: session.avgFps,
    // Prefer the agent's real values computed from raw PresentMon frame times.
    low1: session.low1pct ?? session.minFps,
    low01: session.low01pct ?? computeZeroPointOneLows(samples ?? []),
    frameTimeMs: session.avgFps > 0 ? 1000 / session.avgFps : null,
    gpuTempAvg: session.gpuTempAvg ?? null,
    gpuTempMax: session.gpuTempMax ?? null,
    gpuLoadAvg: session.gpuLoadAvg ?? null,
    cpuTempAvg: session.cpuTempAvg ?? null,
    cpuLoadAvg: session.cpuLoadAvg ?? null,
  };
}

export type FpsStats = {
  avgFps: number;
  /** minimum reported FPS (session `min_fps`). */
  minFps: number;
  /** maximum reported FPS (session `max_fps`). */
  maxFps: number;
  /** real 1% low. */
  low1: number;
  /** real 0.1% low (null when unknown). */
  low01: number | null;
  /** true when avg/min/max are usable. */
  hasValidFps: boolean;
};

/**
 * [2.1.1] ONE source of truth for the session-detail summary card, the FPS
 * chart reference line and the footer: avg / min / max / 1% low / 0.1% low all
 * derive from the same session values + the same sample series, so no number
 * in one place can contradict another. Falls back to sample extremes when a
 * session-level field is missing/zero; min is clamped to never exceed max.
 */
export function sessionFpsStats(session: GameSession, samples?: FpsSample[] | null): FpsStats {
  const valid = (samples ?? []).filter(
    (sample) => typeof sample.fps === 'number' && Number.isFinite(sample.fps) && sample.fps >= 0,
  );

  const sampleMin = valid.length > 0 ? Math.min(...valid.map((sample) => sample.fps)) : null;
  const sampleMax = valid.length > 0 ? Math.max(...valid.map((sample) => sample.fps)) : null;
  const sampleAvg =
    valid.length > 0 ? valid.reduce((sum, sample) => sum + sample.fps, 0) / valid.length : null;

  const avgFps =
    Number.isFinite(session.avgFps) && session.avgFps > 0 ? session.avgFps : (sampleAvg ?? 0);
  const maxFps =
    Number.isFinite(session.maxFps) && session.maxFps > 0
      ? session.maxFps
      : (sampleMax ?? avgFps);
  let minFps =
    Number.isFinite(session.minFps) && session.minFps > 0
      ? session.minFps
      : (sampleMin ?? avgFps);
  if (maxFps > 0) minFps = Math.min(minFps, maxFps);

  const low1 =
    session.low1pct != null && session.low1pct > 0
      ? session.low1pct
      : minFps;
  const low01 =
    session.low01pct != null && session.low01pct > 0
      ? session.low01pct
      : computeZeroPointOneLows(valid);

  return {
    avgFps,
    minFps,
    maxFps,
    low1,
    low01,
    hasValidFps: avgFps > 0 && maxFps > 0,
  };
}

/**
 * Relative difference between `a` (A) and `b` (B): `+18.4%` / `−3.2 ms` style.
 * Percent mode is used for ratios (FPS, Lows, frame time %, temps) and plain
 * unit mode for absolute values (frame time ms, temperatures, loads).
 */
export function formatDiff(
  a: number,
  b: number,
  options: { percent?: boolean; unit?: string },
): string {
  const delta = b - a;
  const magnitude = Math.abs(a) > 0 ? Math.abs(a) : 1;
  const percent = (Math.abs(delta) / magnitude) * 100;
  const sign = delta > 0 ? '+' : '−';

  if (options.percent) return `${sign}${percent.toFixed(1)}%`;

  return `${sign}${Math.abs(delta).toFixed(1)}${options.unit ?? ''}`;
}

/**
 * Colors a difference for a metric: `colors.accent` (green) when `b` is better
 * than `a`, `colors.danger` (red) when it is worse.
 */
export function diffColor(
  a: number,
  b: number,
  better: 'up' | 'down',
  colors: { accent: string; danger: string },
): string {
  const improved = better === 'up' ? b > a : b < a;
  return improved ? colors.accent : colors.danger;
}
