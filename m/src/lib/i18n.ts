/**
 * Tiny hand-rolled translation layer – two languages, no runtime dependency.
 * `en` is the source of truth for the key set; `cs` must mirror it exactly.
 */

export const LANGUAGES = ['en', 'cs'] as const;

export type Language = (typeof LANGUAGES)[number];

export const DEFAULT_LANGUAGE: Language = 'en';

const en = {
  /* Shared actions */
  retry: 'Try again',
  cancel: 'Cancel',
  close: 'Close',
  save: 'Save',
  back: 'Back',
  backToList: 'Back to list',
  addGame: 'Add game',
  addGameSubmit: 'Add',
  renameGame: 'Rename game',
  languageToggle: 'Switch language',
  themeToggle: 'Switch theme',
  themeDark: 'Dark',
  themeLight: 'Light',
  offlineBadge: 'Offline data',
  offlineSynced: 'synced {time}',
  offlineHint: 'Showing data saved on this device.',

  /* Connection (Neon Data API) */
  connectionTitle: 'Connection',
  connectionUrlLabel: 'Neon Data API URL',
  connectionUrlPlaceholder:
    'https://ep-dark-base-bhm8rvp5.apirest.c-10.eu-central-1.aws.neon.tech/neondb/rest/v1',
  connectionAuthUrlLabel: 'Neon Auth URL (optional)',
  connectionAuthUrlPlaceholder: 'Derived automatically from Data API URL',
  connectionApiKeyLabel: 'Neon API key / JWT (optional)',
  connectionApiKeyPlaceholder: 'Enter a JWT or leave it empty',
  connectionHint:
    'Without a JWT key, an anonymous JWT is fetched from Neon Auth automatically.',
  connectionSave: 'Save',
  connectionSaveFailed: 'The settings could not be saved',

  /* Game list */
  gamesTitle: 'Your games',
  pcTelemetry: 'PC telemetry',
  searchGames: 'Search games',
  clearSearch: 'Clear search',
  recentlyPlayed: 'Recently played',
  loadingTelemetry: 'Loading telemetry…',
  loadFailed: "Couldn't load data",
  noGamesTitle: 'No games yet',
  noGamesBody: 'Start the pc-agent or add a game manually.',
  nothingFoundTitle: 'Nothing found',
  nothingFoundBody: 'Try a different game name.',

  /* Game card */
  cardAverageA11y: '{name}, average {fps} FPS',
  cardNoDataA11y: '{name}, no data yet',
  lastPlayed: 'last played {date}',
  noDataYet: 'no data yet',
  /* [2.2.3] unified states: no valid FPS + demo/test executables */
  noFps: 'no valid FPS',
  noFpsShort: 'no FPS',
  demoTestBadge: 'Demo / test',

  /* Game detail */
  loadingGame: 'Loading game…',
  gameNotFound: 'Game not found',
  gameNotFoundBody: 'This record may no longer be available.',
  missingGameId: 'The game identifier is missing.',
  manualGame: 'Manually added game',
  noDataTitle: 'No data yet',
  noDataBody:
    'Once the pc-agent uploads its first session, average FPS and the chart will appear here.',
  playDays: 'Days played',
  averageFps: 'Average FPS',
  minLabel: 'Min',
  maxLabel: 'Max',
  previousSession: 'vs. previous session',
  loadingChart: 'Loading FPS history…',
  chartLoadFailed: "Couldn't load FPS history",
  noSamplesTitle: 'No FPS samples',
  noSamplesBody: 'No chart data is stored for this session.',
  chartFootnote:
    'Data captured by PresentMon. Summary (avg, min, max, 1% low) is computed from raw frame times; the chart shows short-interval FPS samples (downsampled, minimum preserved).',
  chartTitle: 'FPS over time',
  chartHint: 'Drag to inspect',
  fpsChartNote:
    'Summary (avg, min, max), the 1% low line and this footer use the same session data; the curve shows short-interval FPS samples (downsampled, minimum preserved).',
  lowFpsRef: '1% LOWS',

  /* Game form */
  addGameHint: 'The name appears in the app; the process lets the pc-agent recognize the game.',
  renameGameHint: 'The change is saved to the database and appears on your other devices.',
  gameName: 'Game name',
  gameNamePlaceholder: 'e.g. Cyberpunk 2077',
  processOptional: 'Process (optional)',
  processPlaceholder: 'e.g. Cyberpunk2077.exe',
  processName: 'Process name',

  /* Live status ("Právě hraji") */
  liveNow: 'Now playing',
  liveSessionTitle: 'Live Telemetry',
  liveSessionDuration: 'Play duration',
  viewGameHistory: 'View Game History',

  /* Session details: badges, telemetry, note, compare */
  badgeResolution: 'Resolution',
  badgeDisplayMode: 'Window mode',
  badgeGraphicsApi: 'Graphics API',
  badgeQualityPreset: 'Quality preset',
  badgeDlss: 'DLSS',
  badgeFsr: 'FSR',
  badgeRayTracing: 'Ray Tracing',
  badgeVsync: 'V-Sync',
  badgeFpsLimit: 'FPS limit',
  telemetryTitle: 'Hardware telemetry',
  telemetryGpuTempAvg: 'GPU temp (avg)',
  telemetryGpuTempMax: 'GPU temp (max)',
  telemetryGpuLoad: 'GPU load',
  telemetryCpuTempAvg: 'CPU temp (avg)',
  telemetryCpuTempMax: 'CPU temp (max)',
  telemetryCpuLoad: 'CPU load',
  temperatureGpu: 'GPU temperature',
  temperatureCpu: 'CPU temperature',
  temperatureChartTitle: 'GPU & CPU temperature',
  loadChartTitle: 'GPU & CPU load',
  legendGpu: 'GPU',
  legendCpu: 'CPU',
  noteLabel: 'Note',
  notePlaceholder: 'e.g. Ultra + DLSS Quality',
  noteSaved: 'Saved',

  /* Session compare */
  compareSessions: 'Compare sessions',
  compareTitle: 'Session A vs. Session B',
  comparePickA: 'Tap to select session A',
  comparePickB: 'Tap to select session B',
  compareClose: 'Close',
  compareAvgFps: 'Avg FPS',
  compareLow1: '1% Lows',
  compareLow01: '0.1% Lows',
  compareFrameTime: 'Frame Time (ms)',
  compareGpuTempAvg: 'GPU temp (avg)',
  compareGpuTempMax: 'GPU temp (max)',
  compareGpuLoad: 'GPU load',
  compareCpuTemp: 'CPU temp',
  compareCpuLoad: 'CPU load',
  compareSettings: 'Settings',

  /* Errors */
  errorSchemaMissing: 'The tables are missing. Run neon/neon_schema.sql in the SQL Editor.',
  errorPermission:
    'The database rejected the request. Check grants in neon/neon_schema.sql.',
  errorNeonAuth:
    'Authentication required (401/PGRST302). Enable Neon Auth in the Neon Console for anonymous JWT access, or enter a JWT token as the API key.',
  errorDuplicate: 'A game with this process name already exists.',
  errorGeneric: 'Something went wrong. Please try again.',

  /* Thermal throttling (v1.4.0) */
  thermalThrottlingBadge: 'Thermal Throttling',
  thermalThrottlingGpu: 'GPU thermal throttling detected',
  thermalThrottlingCpu: 'CPU thermal throttling detected',
  thermalThrottlingBoth: 'GPU & CPU thermal throttling detected',

  /* Hide/unhide game (v1.4.0) */
  hideGame: 'Hide / Not a game',
  unhideGame: 'Show in list',
  hideGameConfirm: 'Hide this game from the list?',
  unhideGameConfirm: 'Show this game in the list again?',
  showHiddenGames: 'Show hidden games',
  hideHiddenGames: 'Hide hidden games',
} as const;

export type TranslationKey = keyof typeof en;

const cs: Record<TranslationKey, string> = {
  retry: 'Zkusit znovu',
  cancel: 'Zrušit',
  close: 'Zavřít',
  save: 'Uložit',
  back: 'Zpět',
  backToList: 'Zpět na seznam',
  addGame: 'Přidat hru',
  addGameSubmit: 'Přidat',
  renameGame: 'Přejmenovat hru',
  languageToggle: 'Přepnout jazyk',
  themeToggle: 'Přepnout motiv',
  themeDark: 'Tmavý',
  themeLight: 'Světlý',
  offlineBadge: 'Offline data',
  offlineSynced: 'staženo {time}',
  offlineHint: 'Zobrazují se data uložená v tomto zařízení.',

  /* Connection (Neon Data API) */
  connectionTitle: 'Připojení',
  connectionUrlLabel: 'Neon Data API URL',
  connectionUrlPlaceholder:
    'https://ep-dark-base-bhm8rvp5.apirest.c-10.eu-central-1.aws.neon.tech/neondb/rest/v1',
  connectionAuthUrlLabel: 'Neon Auth URL (volitelná)',
  connectionAuthUrlPlaceholder: 'Odvodí se automaticky z Data API URL',
  connectionApiKeyLabel: 'Neon API klíč / JWT (volitelný)',
  connectionApiKeyPlaceholder: 'Zadejte JWT nebo ponechte prázdné',
  connectionHint:
    'Bez vlastního JWT klíče se anonymní JWT automaticky načte z Neon Auth.',
  connectionSave: 'Uložit',
  connectionSaveFailed: 'Nastavení se nepodařilo uložit',

  gamesTitle: 'Vaše hry',
  pcTelemetry: 'telemetrie z PC',
  searchGames: 'Hledat hru',
  clearSearch: 'Vymazat hledání',
  recentlyPlayed: 'Naposledy hráno',
  loadingTelemetry: 'Načítám telemetrii…',
  loadFailed: 'Data se nepodařilo načíst',
  noGamesTitle: 'Zatím žádné hry',
  noGamesBody: 'Spusťte pc-agent, nebo hru přidejte ručně.',
  nothingFoundTitle: 'Nic nenalezeno',
  nothingFoundBody: 'Zkuste jiný název hry.',

  cardAverageA11y: '{name}, průměrně {fps} FPS',
  cardNoDataA11y: '{name}, zatím žádná data',
  lastPlayed: 'naposledy {date}',
  noDataYet: 'zatím žádná data',
  noFps: 'žádné platné FPS',
  noFpsShort: 'bez FPS',
  demoTestBadge: 'Demo / test',

  loadingGame: 'Načítám hru…',
  gameNotFound: 'Hra nenalezena',
  gameNotFoundBody: 'Záznam už možná není dostupný.',
  missingGameId: 'Chybí identifikátor hry.',
  manualGame: 'Ručně přidaná hra',
  noDataTitle: 'Zatím žádná data',
  noDataBody:
    'Jakmile pc-agent nahraje první seanci, objeví se zde průměrné FPS i graf průběhu.',
  playDays: 'Dny hraní',
  averageFps: 'Průměrné FPS',
  minLabel: 'Min',
  maxLabel: 'Max',
  previousSession: 'oproti předchozí seanci',
  loadingChart: 'Načítám průběh FPS…',
  chartLoadFailed: 'Průběh FPS se nepodařilo načíst',
  noSamplesTitle: 'Žádné vzorky FPS',
  noSamplesBody: 'Pro tuto seanci nejsou uložená žádná data průběhu.',
  chartFootnote:
    'Data zachycená přes PresentMon. Souhrn (průměr, min, max, 1% low) vychází z raw snímků; graf zobrazuje průměr FPS v kratších úsecích (downsampled, zachování minima).',
  chartTitle: 'Průběh FPS',
  chartHint: 'Přejeďte prstem',
  fpsChartNote:
    'Souhrn (průměr, min, max), čárkovaná 1% low čára i tato patička vycházejí ze stejných dat seance; křivka zobrazuje průměr FPS v kratších úsecích (downsampled, zachování minima).',
  lowFpsRef: '1% LOWS',

  addGameHint: 'Název se zobrazí v aplikaci, proces slouží pc-agentovi k rozpoznání hry.',
  renameGameHint: 'Změna se uloží do databáze a projeví se i na ostatních zařízeních.',
  gameName: 'Název hry',
  gameNamePlaceholder: 'Např. Cyberpunk 2077',
  processOptional: 'Proces (nepovinné)',
  processPlaceholder: 'Např. Cyberpunk2077.exe',
  processName: 'Název procesu',

  /* Live status ("Právě hraji") */
  liveNow: 'Právě hraji',
  liveSessionTitle: 'Živá telemetrie',
  liveSessionDuration: 'Doba hry',
  viewGameHistory: 'Zobrazit historii hry',

  /* Session details: badges, telemetry, note, compare */
  badgeResolution: 'Rozlišení',
  badgeDisplayMode: 'Režim okna',
  badgeGraphicsApi: 'Grafické API',
  badgeQualityPreset: 'Preset kvality',
  badgeDlss: 'DLSS',
  badgeFsr: 'FSR',
  badgeRayTracing: 'Ray Tracing',
  badgeVsync: 'V-Sync',
  badgeFpsLimit: 'FPS limit',
  telemetryTitle: 'Hardwarová telemetrie',
  telemetryGpuTempAvg: 'Teplota GPU (průměr)',
  telemetryGpuTempMax: 'Teplota GPU (max)',
  telemetryGpuLoad: 'Vytížení GPU',
  telemetryCpuTempAvg: 'Teplota CPU (průměr)',
  telemetryCpuTempMax: 'Teplota CPU (max)',
  telemetryCpuLoad: 'Vytížení CPU',
  temperatureGpu: 'Teplota GPU',
  temperatureCpu: 'Teplota CPU',
  temperatureChartTitle: 'Teplota GPU a CPU',
  loadChartTitle: 'Vytížení GPU a CPU',
  legendGpu: 'GPU',
  legendCpu: 'CPU',
  noteLabel: 'Poznámka',
  notePlaceholder: 'např. Ultra + DLSS Quality',
  noteSaved: 'Uloženo',

  /* Session compare */
  compareSessions: 'Porovnat relace',
  compareTitle: 'Relace A vs. Relace B',
  comparePickA: 'Klepněte pro výběr relace A',
  comparePickB: 'Klepněte pro výběr relace B',
  compareClose: 'Zavřít',
  compareAvgFps: 'Průměrné FPS',
  compareLow1: '1% Lows',
  compareLow01: '0.1% Lows',
  compareFrameTime: 'Čas snímku (ms)',
  compareGpuTempAvg: 'Teplota GPU (průměr)',
  compareGpuTempMax: 'Teplota GPU (max)',
  compareGpuLoad: 'Vytížení GPU',
  compareCpuTemp: 'Teplota CPU',
  compareCpuLoad: 'Vytížení CPU',
  compareSettings: 'Nastavení',

  errorSchemaMissing: 'Tabulky nejsou vytvořené. Spusťte neon/neon_schema.sql v SQL Editoru.',
  errorPermission:
    'Databáze odmítla požadavek. Zkontrolujte oprávnění v neon/neon_schema.sql.',
  errorNeonAuth:
    'Chyba ověření (401/PGRST302). Zapněte Neon Auth v Neon Console, aby bylo možné získat anonymní JWT token, nebo zadejte platný JWT klíč.',
  errorDuplicate: 'Hra s tímto názvem procesu už existuje.',
  errorGeneric: 'Něco se pokazilo. Zkuste to prosím znovu.',

  /* Thermal throttling (v1.4.0) */
  thermalThrottlingBadge: 'Thermal Throttling',
  thermalThrottlingGpu: 'Zjištěn thermal throttling GPU',
  thermalThrottlingCpu: 'Zjištěn thermal throttling CPU',
  thermalThrottlingBoth: 'Zjištěn thermal throttling GPU i CPU',

  /* Hide/unhide game (v1.4.0) */
  hideGame: 'Skrýt / Není hra',
  unhideGame: 'Zobrazit v seznamu',
  hideGameConfirm: 'Skrýt tuto hru ze seznamu?',
  unhideGameConfirm: 'Znovu zobrazit tuto hru ve seznamu?',
  showHiddenGames: 'Zobrazit skryté hry',
  hideHiddenGames: 'Skrýt skryté hry',
};

const dictionaries: Record<Language, Record<TranslationKey, string>> = { en, cs };

export function isLanguage(value: unknown): value is Language {
  return typeof value === 'string' && (LANGUAGES as readonly string[]).includes(value);
}

export type TranslationParams = Record<string, string | number>;

export function translate(
  language: Language,
  key: TranslationKey,
  params?: TranslationParams,
): string {
  const template = dictionaries[language][key];

  if (!params) return template;

  return template.replace(/\{(\w+)\}/g, (match, token: string) =>
    token in params ? String(params[token]) : match,
  );
}

/* -------------------------------------------------------------------------- */
/*  Plurals                                                                   */
/* -------------------------------------------------------------------------- */

/** `0 games` / `1 game` / `2 games` · `0 her` / `1 hra` / `2 hry` / `5 her` */
export function gamesCount(language: Language, count: number): string {
  if (language === 'cs') {
    if (count === 0) return '0 her';
    if (count === 1) return '1 hra';
    if (count < 5) return `${count} hry`;
    return `${count} her`;
  }

  return count === 1 ? '1 game' : `${count} games`;
}

/** `no data` / `1 session` / `3 sessions` · `žádná data` / `1 seance` / `3 seance` */
export function sessionsCount(language: Language, count: number): string {
  if (language === 'cs') {
    if (count === 0) return 'žádná data';
    if (count === 1) return '1 seance';
    if (count < 5) return `${count} seance`;
    return `${count} seancí`;
  }

  if (count === 0) return 'no data';
  return count === 1 ? '1 session' : `${count} sessions`;
}

/** `1 day` / `3 days` · `1 den` / `3 dny` / `5 dní` */
export function daysCount(language: Language, count: number): string {
  if (language === 'cs') {
    if (count === 1) return '1 den';
    if (count < 5) return `${count} dny`;
    return `${count} dní`;
  }

  return count === 1 ? '1 day' : `${count} days`;
}

/** `1 point` / `240 points` · `1 bod` / `240 bodů` */
export function pointsCount(language: Language, count: number): string {
  if (language === 'cs') {
    if (count === 1) return '1 bod';
    if (count < 5) return `${count} body`;
    return `${count} bodů`;
  }

  return count === 1 ? '1 point' : `${count} points`;
}
