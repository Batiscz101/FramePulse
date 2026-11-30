import { Link } from 'expo-router';
import { useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';

import { formatFps, formatProcessName, formatRelativeDate } from '@/lib/format';
import { useI18n } from '@/lib/i18n-context';
import { hasValidFps, isDemoOrTestExecutable } from '@/lib/session-display';
import { tabularNums } from '@/lib/theme';
import { useTheme } from '@/lib/theme-context';
import { accentFor, type Game } from '@/types/telemetry';

type GameCardProps = {
  game: Game;
};

export function GameCard({ game }: GameCardProps) {
  const { language, t } = useI18n();
  const { mode } = useTheme();
  const session = game.sessions[0];
  const source = formatProcessName(game.processName) || 'PC';
  const [iconFailed, setIconFailed] = useState(false);

  // [2.2.1] Real game icon (extracted from .exe / external db); monogram fallback.
  const iconUri = game.iconUrl && !iconFailed ? game.iconUrl : null;
  const accent = accentFor(game.id, mode);

  // [2.2.3] unified state for items without valid FPS + demo/test handling.
  const sessionValid = session ? hasValidFps(session) : false;
  const isDemoTest = isDemoOrTestExecutable(game.name, game.processName);

  const lastPlayed = session
    ? t('lastPlayed', { date: formatRelativeDate(session.date, language) })
    : null;

  return (
    <Link href={{ pathname: '/game/[id]', params: { id: game.id } }} asChild>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={
          session && sessionValid
            ? t('cardAverageA11y', {
                name: game.name,
                fps: formatFps(session.avgFps, language),
              })
            : t('cardNoDataA11y', { name: game.name })
        }
        className="flex-row items-center gap-3.5 rounded-2xl border border-hairline bg-surface px-4 py-3.5"
        style={({ pressed }) => ({ opacity: pressed ? 0.72 : 1 })}
      >
        <View className="h-11 w-11 items-center justify-center overflow-hidden rounded-xl border border-hairline bg-raised">
          {iconUri ? (
            <Image
              source={{ uri: iconUri }}
              style={{ width: 44, height: 44 }}
              resizeMode="contain"
              onError={() => setIconFailed(true)}
              accessibilityIgnoresInvertColors
            />
          ) : (
            <Text
              className="text-[13px] font-semibold tracking-wide"
              style={{ color: accent }}
            >
              {game.shortName}
            </Text>
          )}
        </View>

        <View className="flex-1">
          <View className="flex-row items-center gap-1.5">
            <Text className="flex-1 text-[15px] font-semibold text-ink" numberOfLines={1}>
              {game.name}
            </Text>
            {isDemoTest ? (
              <View className="rounded-md border border-hairline bg-raised px-1.5 py-0.5">
                <Text className="text-[8px] font-bold uppercase tracking-[1px] text-muted">
                  {t('demoTestBadge')}
                </Text>
              </View>
            ) : null}
          </View>
          <Text className="mt-1 text-[12px] text-muted" numberOfLines={1}>
            {source} · {lastPlayed ?? t('noDataYet')}
          </Text>
          {session && !sessionValid ? (
            <Text className="mt-0.5 text-[11px] font-medium text-faint">{t('noFps')}</Text>
          ) : null}
        </View>

        <View className="items-end">
          <Text className="text-[24px] font-semibold leading-7 text-ink" style={tabularNums}>
            {session && sessionValid ? formatFps(session.avgFps, language) : '—'}
          </Text>
          <Text className="mt-0.5 text-[9px] font-medium uppercase tracking-[1.5px] text-faint">
            {session && sessionValid ? 'FPS' : t('noFpsShort')}
          </Text>
        </View>
      </Pressable>
    </Link>
  );
}
