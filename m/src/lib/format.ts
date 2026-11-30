import type { Language } from '@/lib/i18n';

const EN_MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

const EN_MONTHS_SHORT = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

const WEEKDAYS_SHORT: Record<Language, string[]> = {
  en: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
  cs: ['Ne', 'Po', 'Út', 'St', 'Čt', 'Pá', 'So'],
};

/** Czech genitive month names for `formatLongDate`. */
const CS_MONTHS_GENITIVE = [
  'ledna',
  'února',
  'března',
  'dubna',
  'května',
  'června',
  'července',
  'srpna',
  'září',
  'října',
  'listopadu',
  'prosince',
];

type ParsedDate = { day: number; month: number; year: number; weekday: number };

/** Parses an ISO `YYYY-MM-DD` value without timezone drift. */
export function parseDate(isoDate: string): ParsedDate {
  const [year, month, day] = isoDate.split('-').map(Number);
  const weekday = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  return { day, month, year, weekday };
}

/** `2026-11-16` -> `16. 11.` (cs) / `Nov 16` (en) */
export function formatShortDate(isoDate: string, language: Language = 'en'): string {
  const { day, month } = parseDate(isoDate);
  if (language === 'cs') return `${day}. ${month}.`;
  return `${EN_MONTHS_SHORT[month - 1]} ${day}`;
}

/** `2026-11-16` -> `16. listopadu 2026` (cs) / `November 16, 2026` (en) */
export function formatLongDate(isoDate: string, language: Language = 'en'): string {
  const { day, month, year } = parseDate(isoDate);
  if (language === 'cs') return `${day}. ${CS_MONTHS_GENITIVE[month - 1]} ${year}`;
  return `${EN_MONTHS[month - 1]} ${day}, ${year}`;
}

/** `2026-11-16` -> `Po` (cs) / `Mon` (en) */
export function formatWeekday(isoDate: string, language: Language = 'en'): string {
  return WEEKDAYS_SHORT[language][parseDate(isoDate).weekday];
}

/** `19:42` + 84 -> `19:42 – 21:06` */
export function formatTimeRange(startedAt: string, durationMin: number): string {
  const [hours, minutes] = startedAt.split(':').map(Number);
  const start = hours * 60 + minutes;
  const end = start + durationMin;
  return `${toClock(start)} – ${toClock(end)}`;
}

/** Minutes since midnight -> `HH:MM` (wraps past midnight, rounds fractions). */
export function toClock(minutesSinceMidnight: number): string {
  const normalized = ((Math.round(minutesSinceMidnight) % 1440) + 1440) % 1440;
  const hours = Math.floor(normalized / 60);
  const minutes = normalized % 60;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
}

/** Epoch milliseconds -> local `HH:MM` of the last successful sync. */
export function formatSyncTime(timestamp: number): string {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return '';
  return toClock(date.getHours() * 60 + date.getMinutes());
}

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return `${rest} min`;
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`;
}

/**
 * [2.3.1] Unified duration from raw seconds, same everywhere (session length,
 * live elapsed): `45 s` / `12 min 30 s` / `1 h 5 min`. Rounds to whole seconds.
 */
export function formatDurationSeconds(seconds: number): string {
  const total = Math.max(0, Math.round(Number.isFinite(seconds) ? seconds : 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = total % 60;

  if (hours > 0) {
    return minutes > 0 ? `${hours} h ${minutes} min` : `${hours} h`;
  }
  if (minutes > 0) {
    return rest > 0 ? `${minutes} min ${rest} s` : `${minutes} min`;
  }
  return `${rest} s`;
}

/** Duration `MM:SS` / `H:MM:SS` clock for live playback timers. */
export function formatClockSeconds(seconds: number): string {
  const safe = Math.max(0, Math.round(Number.isFinite(seconds) ? seconds : 0));
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const rest = safe % 60;
  const mm = String(minutes).padStart(2, '0');
  const ss = String(rest).padStart(2, '0');
  return hours > 0 ? `${hours}:${mm}:${ss}` : `${minutes}:${ss}`;
}

/* -------------------------------------------------------------------------- */
/*  [2.2.2 / 2.3.1] relative time + name / path shortening                     */
/* -------------------------------------------------------------------------- */

const DAY_MS = 86_400_000;

function startOfLocalDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

/**
 * [2.2.2] Relative calendar date for `YYYY-MM-DD` or ISO timestamps:
 * `today`/`dnes`, `yesterday`/`včera`, `N days ago`/`před N dny`; falls back
 * to `formatShortDate` beyond a week so nothing is truncated.
 */
export function formatRelativeDate(
  isoDate: string,
  language: Language = 'en',
  now: Date = new Date(),
): string {
  let dayStart: number;
  if (/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) {
    const { year, month, day } = parseDate(isoDate);
    dayStart = new Date(year, month - 1, day).getTime();
  } else {
    const parsed = new Date(isoDate);
    if (Number.isNaN(parsed.getTime())) return isoDate;
    dayStart = startOfLocalDay(parsed);
  }

  const diffDays = Math.round((startOfLocalDay(now) - dayStart) / DAY_MS);
  const cs = language === 'cs';

  if (diffDays === 0) return cs ? 'dnes' : 'today';
  if (diffDays === 1) return cs ? 'včera' : 'yesterday';
  if (diffDays === -1) return cs ? 'zítra' : 'tomorrow';
  if (diffDays > 1 && diffDays < 7) {
    return cs ? `před ${diffDays} dny` : `${diffDays} days ago`;
  }

  const { date } = /^\d{4}-\d{2}-\d{2}$/.test(isoDate)
    ? { date: isoDate }
    : (() => {
        const parsed = new Date(isoDate);
        const p = (value: number) => String(value).padStart(2, '0');
        return {
          date: `${parsed.getFullYear()}-${p(parsed.getMonth() + 1)}-${p(parsed.getDate())}`,
        };
      })();
  return formatShortDate(date, language);
}

/** [2.2.2] Relative timestamp for sync info, falls back to `HH:MM`. */
export function formatRelativeTime(
  timestampMs: number,
  language: Language = 'en',
  now: number = Date.now(),
): string {
  if (!Number.isFinite(timestampMs)) return '';
  const diffSeconds = Math.max(0, Math.round((now - timestampMs) / 1000));
  const cs = language === 'cs';

  if (diffSeconds < 45) return cs ? 'právě teď' : 'just now';
  const minutes = Math.round(diffSeconds / 60);
  if (minutes < 60) return cs ? `před ${minutes} min` : `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return cs ? `před ${hours} h` : `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return cs ? `před ${days} dny` : `${days} days ago`;

  const date = new Date(timestampMs);
  return toClock(date.getHours() * 60 + date.getMinutes());
}

/**
 * [2.2.2] Shorten a file path keeping the file name; `C:\Games\X\game.exe`
 * -> `game.exe`. Middle-truncate with `…` when still too long.
 */
export function shortenPath(value: string | null | undefined, maxLength = 32): string {
  if (!value) return '';
  const normalized = value.trim().replace(/[\\/]+/g, '/');
  const fileName = normalized.split('/').filter(Boolean).pop() ?? normalized;
  return truncateMiddle(fileName, maxLength);
}

/** `Cyberpunk2077.exe` -> `Cyberpunk2077`; strips directory, `.exe`, extra spaces. */
export function formatProcessName(value: string | null | undefined): string {
  if (!value) return '';
  const normalized = value.trim().replace(/[\\/]+/g, '/');
  const fileName = normalized.split('/').filter(Boolean).pop() ?? normalized;
  const withoutExt = fileName.replace(/\.exe$/i, '').replace(/\.(com|bat|cmd|scr)$/i, '');
  return withoutExt.replace(/\s+/g, ' ').trim();
}

/** Truncate in the middle (`A…Z`) instead of cutting the end; keeps extremes. */
export function truncateMiddle(value: string, maxLength: number): string {
  if (maxLength < 4) return value.slice(0, Math.max(0, maxLength));
  if (value.length <= maxLength) return value;
  const keep = maxLength - 1; // 1 for the ellipsis
  const head = Math.ceil(keep / 2);
  const tail = Math.floor(keep / 2);
  return `${value.slice(0, head)}…${value.slice(value.length - tail)}`;
}

/** Rounded FPS value with a locale-aware thousands separator (`1 240` / `1,240`). */
export function formatFps(value: number, language: Language = 'en'): string {
  const rounded = Math.round(value);
  const separator = language === 'cs' ? '\u00A0' : ',';
  return String(rounded).replace(/\B(?=(\d{3})+(?!\d))/g, separator);
}

export function formatSignedFps(delta: number, language: Language = 'en'): string {
  const rounded = Math.round(delta);
  if (rounded === 0) return 'no change';
  const sign = rounded > 0 ? '+' : '−';
  return `${sign}${formatFps(Math.abs(rounded), language)} FPS`;
}
