import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, type AppStateStatus } from 'react-native';
import { useFocusEffect } from 'expo-router';

import { type LiveStatusRow } from '@/lib/supabase';
import { fetchLiveStatus } from '@/lib/telemetry-api';
import { useOnReconnect } from '@/hooks/use-reconnect';

/** What the UI consumes – every null field means "not available". */
export type LiveStatus = {
  isPlaying: boolean;
  gameName: string | null;
  processName: string | null;
  startedAt: string | null;
  currentFps: number | null;
  resolution: string | null;
  graphicsApi: string | null;
  gpuTemp: number | null;
  cpuTemp: number | null;
  gpuLoad: number | null;
  cpuLoad: number | null;
};

const POLL_INTERVAL_MS = 5000;
/** The PC agent refreshes the row every few seconds; a margin covers clock offsets. */
const STALE_MS = 30000;

const EMPTY_LIVE_STATUS: LiveStatus = {
  isPlaying: false,
  gameName: null,
  processName: null,
  startedAt: null,
  currentFps: null,
  resolution: null,
  graphicsApi: null,
  gpuTemp: null,
  cpuTemp: null,
  gpuLoad: null,
  cpuLoad: null,
};

function toNullableNumber(value: number | string | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function parseUpdatedAt(value: string | null): Date | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function liveStatusEquals(left: LiveStatus, right: LiveStatus): boolean {
  return (
    left.isPlaying === right.isPlaying &&
    left.gameName === right.gameName &&
    left.processName === right.processName &&
    left.startedAt === right.startedAt &&
    left.currentFps === right.currentFps &&
    left.resolution === right.resolution &&
    left.graphicsApi === right.graphicsApi &&
    left.gpuTemp === right.gpuTemp &&
    left.cpuTemp === right.cpuTemp &&
    left.gpuLoad === right.gpuLoad &&
    left.cpuLoad === right.cpuLoad
  );
}

function toLiveStatus(row: LiveStatusRow | null): LiveStatus {
  if (!row || row.is_playing !== true) return EMPTY_LIVE_STATUS;

  const updatedAt = parseUpdatedAt(row.updated_at);
  if (updatedAt !== null && Date.now() - updatedAt.getTime() > STALE_MS) {
    return EMPTY_LIVE_STATUS;
  }

  return {
    isPlaying: true,
    gameName: row.game_name ?? null,
    processName: row.process_name ?? null,
    startedAt: row.started_at ?? null,
    currentFps: toNullableNumber(row.current_fps),
    resolution: row.resolution ?? null,
    graphicsApi: row.graphics_api ?? null,
    gpuTemp: toNullableNumber(row.gpu_temp),
    cpuTemp: toNullableNumber(row.cpu_temp),
    gpuLoad: toNullableNumber(row.gpu_load),
    cpuLoad: toNullableNumber(row.cpu_load),
  };
}

/**
 * Reads the `live_status` row (id = 'default') of the PC agent. It refreshes
 * when the screen is focused and then every 6 s while the app is in the
 * foreground; when the app goes to the background or the screen is unfocused,
 * the polling stops to save battery and mobile data, and it resumes immediately
 * on return.
 */
export function useLiveStatus(): LiveStatus {
  const [status, setStatus] = useState<LiveStatus>(EMPTY_LIVE_STATUS);
  const [appState, setAppState] = useState<AppStateStatus>((AppState.currentState ?? 'active') as AppStateStatus);
  const mounted = useRef(true);
  // Last successfully fetched raw row; re-evaluated for staleness on a timer
  // and re-applied when a fetch fails (do not blindly keep "isPlaying").
  const lastRowRef = useRef<LiveStatusRow | null>(null);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    const subscription = AppState.addEventListener('change', (next) => setAppState(next));
    return () => subscription.remove();
  }, []);

  const applyRow = useCallback((row: LiveStatusRow | null) => {
    if (!mounted.current) return;
    const next = toLiveStatus(row);
    // Keep the same object identity when nothing changed to avoid rerenders.
    setStatus((current) => (liveStatusEquals(current, next) ? current : next));
  }, []);

  const refresh = useCallback(async () => {
    try {
      const row = await fetchLiveStatus();
      lastRowRef.current = row;
      applyRow(row);
    } catch {
      // Transient network errors: re-apply staleness to the last known row
      // instead of blindly keeping `isPlaying=true` forever.
      applyRow(lastRowRef.current);
    }
  }, [applyRow]);

  // Re-evaluate staleness on a timer even without a new fetch (and after a
  // failed fetch), so a stale `is_playing=true` is cleared on time.
  const reEvaluate = useCallback(() => {
    applyRow(lastRowRef.current);
  }, [applyRow]);

  // Poll only while the app is in the foreground; the focus effect refreshes
  // immediately when the app/screen returns to the foreground.
  const pollingActive = appState === 'active';

  useEffect(() => {
    if (!pollingActive) return undefined;
    const interval = setInterval(() => {
      void refresh();
    }, POLL_INTERVAL_MS);
    const staleTimer = setInterval(() => {
      reEvaluate();
    }, POLL_INTERVAL_MS);
    return () => {
      clearInterval(interval);
      clearInterval(staleTimer);
    };
  }, [pollingActive, refresh, reEvaluate]);

  // Refresh immediately when connectivity returns.
  useOnReconnect(refresh);

  useFocusEffect(
    useCallback(() => {
      void refresh();
    }, [refresh]),
  );

  return status;
}
