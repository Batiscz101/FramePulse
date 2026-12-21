-- FramePulse – database schema for the Neon Data API (PostgREST).
-- Run the whole file in the SQL Editor of your Neon project (database `neondb`).
-- The script is idempotent: it can be run repeatedly without errors.
-- Access rules: the Data API serves the `anonymous` and `authenticated`
-- roles through the GRANTs below (no RLS policies, unlike the old Supabase
-- schema).

-- ---------------------------------------------------------------------------
-- 1. Tabulky
-- ---------------------------------------------------------------------------

-- One game tracked by pc-agent (identified by process name).
create table if not exists public.games (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) > 0),
  process_name text,
  created_at timestamptz not null default now()
);

comment on table public.games is 'Games tracked by pc-agent (name + process).';
comment on column public.games.process_name is 'Executable file name, e.g. Cyberpunk2077.exe.';

-- v1.3.0: real game icon extracted from the .exe by pc-agent (PNG data URI),
-- or an external icon URL; NULL falls back to a generated monogram in the app.
alter table public.games add column if not exists icon text;
comment on column public.games.icon is 'Game icon: PNG data URI (data:image/png;base64,...) extracted from the .exe, or an icon URL; NULL = monogram fallback.';

-- v1.4.0: user can mark a game as hidden (not a game / ignore).
alter table public.games add column if not exists is_hidden boolean not null default false;
comment on column public.games.is_hidden is 'When true, the game is hidden from the default list (user marked it as "not a game").';

-- One playthrough (game session) of a game.
create table if not exists public.sessions (
  id uuid primary key default gen_random_uuid(),
  game_id uuid not null references public.games (id) on delete cascade,
  played_at timestamptz not null default now(),
  avg_fps numeric(7, 2) not null default 0 check (avg_fps >= 0),
  min_fps numeric(7, 2) not null default 0 check (min_fps >= 0),
  max_fps numeric(7, 2) not null default 0 check (max_fps >= 0),
  duration_seconds integer not null default 0 check (duration_seconds >= 0),
  -- v1.2.0: game facts and telemetry captured during the session.
  resolution text,
  display_mode text,
  graphics_api text,
  game_settings jsonb,
  note text,
  gpu_temp_avg numeric(5, 2),
  gpu_temp_max numeric(5, 2),
  gpu_load_avg numeric(5, 2),
  cpu_temp_max double precision,
  cpu_temp_avg numeric(5, 2),
  cpu_load_avg numeric(5, 2),
  -- v1.3.0: real 1% low / 0.1% low computed from raw PresentMon frame times.
  low_1pct numeric(7, 2),
  low_0_1pct numeric(7, 2),
  -- v1.4.0: thermal throttling detection.
  thermal_throttling boolean not null default false,
  thermal_throttling_reason text
);

comment on table public.sessions is 'Individual playthroughs with aggregated FPS values.';
comment on column public.sessions.played_at is 'Start of the session (UTC).';
comment on column public.sessions.duration_seconds is 'Duration of the session in seconds.';
comment on column public.sessions.resolution is 'Game window resolution, e.g. 2560x1440.';
comment on column public.sessions.display_mode is 'Window mode: Fullscreen, Borderless or Windowed.';
comment on column public.sessions.graphics_api is 'Graphics API: DX12, DX11, Vulkan or OpenGL.';
comment on column public.sessions.game_settings is 'Key graphics settings read from the game config: quality, dlss, fsr, ray_tracing, vsync, fps_limit (JSON object).';
comment on column public.sessions.note is 'Optional user note on the session.';
comment on column public.sessions.gpu_temp_avg is 'Average GPU temperature in °C during the session.';
comment on column public.sessions.gpu_temp_max is 'Maximum GPU temperature in °C during the session.';
comment on column public.sessions.gpu_load_avg is 'Average GPU load in % during the session.';
comment on column public.sessions.cpu_temp_avg is 'Average CPU temperature in °C during the session.';
comment on column public.sessions.cpu_load_avg is 'Average CPU load in % during the session.';
comment on column public.sessions.low_1pct is 'Real 1% low FPS computed from raw PresentMon frame times.';
comment on column public.sessions.low_0_1pct is 'Real 0.1% low FPS computed from raw PresentMon frame times.';
comment on column public.sessions.thermal_throttling is 'Whether thermal throttling was detected during the session.';
comment on column public.sessions.thermal_throttling_reason is 'Which component triggered throttling: gpu, cpu, or both.';

-- Existing installs: add columns introduced in later versions without touching the table.
alter table public.sessions add column if not exists played_at timestamptz not null default now();
alter table public.sessions add column if not exists avg_fps numeric(7, 2) not null default 0;
alter table public.sessions add column if not exists min_fps numeric(7, 2) not null default 0;
alter table public.sessions add column if not exists max_fps numeric(7, 2) not null default 0;
alter table public.sessions add column if not exists duration_seconds integer not null default 0;
alter table public.sessions add column if not exists resolution text;
alter table public.sessions add column if not exists display_mode text;
alter table public.sessions add column if not exists graphics_api text;
alter table public.sessions add column if not exists game_settings jsonb;
alter table public.sessions add column if not exists note text;
alter table public.sessions add column if not exists gpu_temp_avg numeric(5, 2);
alter table public.sessions add column if not exists gpu_temp_max numeric(5, 2);
alter table public.sessions add column if not exists gpu_load_avg numeric(5, 2);
alter table public.sessions add column if not exists cpu_temp_avg numeric(5, 2);
alter table public.sessions add column if not exists cpu_load_avg numeric(5, 2);
alter table public.sessions add column if not exists low_1pct numeric(7, 2);
alter table public.sessions add column if not exists low_0_1pct numeric(7, 2);
alter table public.sessions add column if not exists thermal_throttling boolean not null default false;
alter table public.sessions add column if not exists thermal_throttling_reason text;

-- Time series of FPS within one session.
create table if not exists public.fps_samples (
  id bigint generated by default as identity primary key,
  session_id uuid not null references public.sessions (id) on delete cascade,
  timestamp_offset numeric(10, 3) not null check (timestamp_offset >= 0),
  fps numeric(7, 2) not null check (fps >= 0),
  gpu_temp numeric(5, 2),
  cpu_temp numeric(5, 2),
  gpu_load numeric(5, 2),
  cpu_load numeric(5, 2)
);

comment on table public.fps_samples is 'FPS samples during the session.';
comment on column public.fps_samples.timestamp_offset is 'Seconds from the start of the session.';
comment on column public.fps_samples.fps is 'Measured FPS at the given time.';
comment on column public.fps_samples.gpu_temp is 'GPU temperature in °C at the sample (nullable).';
comment on column public.fps_samples.cpu_temp is 'CPU temperature in °C at the sample (nullable).';
comment on column public.fps_samples.gpu_load is 'GPU load in % at the sample (nullable).';
comment on column public.fps_samples.cpu_load is 'CPU load in % at the sample (nullable).';

-- Existing installs: add the telemetry columns without touching the table.
alter table public.fps_samples add column if not exists gpu_temp numeric(5, 2);
alter table public.fps_samples add column if not exists cpu_temp numeric(5, 2);
alter table public.fps_samples add column if not exists gpu_load numeric(5, 2);
alter table public.fps_samples add column if not exists cpu_load numeric(5, 2);

-- Live status: the "právě hraji" row. The table has a single row (id = 'default').
create table if not exists public.live_status (
  id text primary key default 'default',
  is_playing boolean not null default false,
  game_name text,
  process_name text,
  started_at timestamptz,
  current_fps numeric(7, 2),
  resolution text,
  graphics_api text,
  gpu_temp numeric(5, 2),
  cpu_temp numeric(5, 2),
  gpu_load numeric(5, 2),
  cpu_load numeric(5, 2),
  updated_at timestamptz not null default now()
);

comment on table public.live_status is 'Live "právě hraji" status written by the agent (singleton row).';
comment on column public.live_status.id is 'Fixed id of the singleton row (default).';
comment on column public.live_status.is_playing is 'True while the agent measures a game.';
comment on column public.live_status.game_name is 'Name of the measured game (e.g. from the window title).';
comment on column public.live_status.process_name is 'Executable file name of the measured game, e.g. Cyberpunk2077.exe.';
comment on column public.live_status.started_at is 'When the current session was detected (UTC).';
comment on column public.live_status.current_fps is 'Live FPS of the current session, when measurable.';
comment on column public.live_status.resolution is 'Window resolution of the current session, e.g. 2560x1440.';
comment on column public.live_status.graphics_api is 'Graphics API of the current session: DX12, DX11, Vulkan or OpenGL.';
comment on column public.live_status.gpu_temp is 'GPU temperature in °C, when the agent can read it.';
comment on column public.live_status.cpu_temp is 'CPU temperature in °C, when the agent can read it.';
comment on column public.live_status.gpu_load is 'GPU load in %, when the agent can read it.';
comment on column public.live_status.cpu_load is 'CPU load in %, when the agent can read it.';
comment on column public.live_status.update_at is 'When the agent last wrote this row.';

-- Existing installs: add the telemetry/fact columns without touching the table.
alter table public.live_status add column if not exists resolution text;
alter table public.live_status add column if not exists graphics_api text;
alter table public.live_status add column if not exists gpu_temp numeric(5, 2);
alter table public.live_status add column if not exists cpu_temp numeric(5, 2);
alter table public.live_status add column if not exists gpu_load numeric(5, 2);
alter table public.live_status add column if not exists cpu_load numeric(5, 2);

-- ---------------------------------------------------------------------------
-- 2. Indexy
-- ---------------------------------------------------------------------------

-- One game per process. The full unique index (without WHERE) allows multiple
-- manually added games without a process – NULL values are not compared in the UNIQUE index.
drop index if exists public.games_process_name_key;
create unique index if not exists games_process_name_key
  on public.games (process_name);

create index if not exists games_name_idx
  on public.games (lower(name));

-- Index for filtering hidden games
create index if not exists games_is_hidden_idx
  on public.games (is_hidden);

create index if not exists sessions_game_id_played_at_idx
  on public.sessions (game_id, played_at desc);

-- Samples are unique per time within a session. The agent deletes and re-inserts
-- before uploading; the index is a duplicate safety net. If duplicates already
-- exist in the data, the index is not created (the script does not crash).
drop index if exists public.fps_samples_session_id_timestamp_offset_idx;

do $$
begin
  if exists (
    select 1
    from public.fps_samples
    group by session_id, timestamp_offset
    having count(*) > 1
  ) then
    raise notice 'fps_samples contains duplicates, the unique index is not created.';
  else
    execute 'create unique index if not exists fps_samples_session_offset_key '
            'on public.fps_samples (session_id, timestamp_offset)';
  end if;
end
$$;

-- ---------------------------------------------------------------------------
-- 3. Práva (roly `anonymous` a `authenticated`)
-- ---------------------------------------------------------------------------

grant usage on schema public to anonymous, authenticated;
grant select, insert, update, delete on public.games to anonymous, authenticated;
grant select, insert, update, delete on public.sessions to anonymous, authenticated;
grant select, insert, update, delete on public.fps_samples to anonymous, authenticated;
grant select, insert, update, delete on public.live_status to anonymous, authenticated;

-- The Identity column fps_samples.id needs a sequence.
grant usage, select on all sequences in schema public to anonymous, authenticated;

-- ---------------------------------------------------------------------------
-- 4. Sample data (optional – delete if you don't want them)
-- ---------------------------------------------------------------------------

-- insert into public.games (name, process_name)
-- values ('Cyberpunk 2077', 'Cyberpunk2077.exe')
-- on conflict (process_name) do nothing;

-- ---------------------------------------------------------------------------
-- 4. Multi-user isolation (Neon Auth + Row-Level Security)
-- ---------------------------------------------------------------------------
alter table public.games add column if not exists user_id text default auth.user_id();
alter table public.sessions add column if not exists user_id text default auth.user_id();
alter table public.fps_samples add column if not exists user_id text default auth.user_id();
alter table public.live_status add column if not exists user_id text default auth.user_id();
alter table public.live_status alter column id set default auth.user_id();

drop index if exists public.games_process_name_key;
create unique index if not exists games_user_process_name_key on public.games (user_id, process_name);

alter table public.games enable row level security;
alter table public.sessions enable row level security;
alter table public.fps_samples enable row level security;
alter table public.live_status enable row level security;

drop policy if exists "games_owner_policy" on public.games;
create policy "games_owner_policy" on public.games for all to authenticated using (auth.user_id() = user_id) with check (auth.user_id() = user_id);

drop policy if exists "sessions_owner_policy" on public.sessions;
create policy "sessions_owner_policy" on public.sessions for all to authenticated using (auth.user_id() = user_id) with check (auth.user_id() = user_id);

drop policy if exists "fps_samples_owner_policy" on public.fps_samples;
create policy "fps_samples_owner_policy" on public.fps_samples for all to authenticated using (auth.user_id() = user_id) with check (auth.user_id() = user_id);

drop policy if exists "live_status_owner_policy" on public.live_status;
create policy "live_status_owner_policy" on public.live_status for all to authenticated using (auth.user_id() = user_id) with check (auth.user_id() = user_id);

revoke all on public.games, public.sessions, public.fps_samples, public.live_status from anonymous;
grant select, insert, update, delete on public.games, public.sessions, public.fps_samples, public.live_status to authenticated;
grant usage, select on all sequences in schema public to authenticated;


-- ---------------------------------------------------------------------------
-- 5. Chart downsampling (v1.3.0, task 3.1.1)
-- ---------------------------------------------------------------------------

-- Reduces a session's FPS series to at most ~p_max_points (default 100) points
-- for fast loading/rendering on long sessions. Points are bucketed by order;
-- per bucket the LOWEST FPS row is kept (drops are not smoothed away), and the
-- first/last plus global minimum/maximum samples are always preserved so the
-- chart's extremes match the full-resolution data. Callable via PostgREST RPC:
--   POST /rest/v1/rpc/fps_samples_downsampled
--   { "p_session_id": "<uuid>", "p_max_points": 100 }
create or replace function public.fps_samples_downsampled(
  p_session_id uuid,
  p_max_points integer default 100
)
returns setof public.fps_samples
language sql
stable
security invoker
as $func$
  with ordered as (
    select
      s.*,
      (row_number() over (order by s.timestamp_offset asc, s.id asc) - 1) as rn,
      count(*) over () as total
    from public.fps_samples s
    where s.session_id = p_session_id
  ),
  bucketed as (
    select
      o.*,
      floor(
        o.rn * least(greatest(1, coalesce(p_max_points, 100)), o.total)::numeric / o.total
      )::int as bucket
    from ordered o
  ),
  min_per_bucket as (
    select distinct on (b.bucket)
      b.id, b.session_id, b.timestamp_offset, b.fps,
      b.gpu_temp, b.cpu_temp, b.gpu_load, b.cpu_load, b.user_id
    from bucketed b
    order by b.bucket, b.fps asc, b.timestamp_offset asc, b.id asc
  ),
  extras as (
    (select id, session_id, timestamp_offset, fps, gpu_temp, cpu_temp, gpu_load, cpu_load, user_id
       from ordered order by timestamp_offset asc, id asc limit 1)
    union all
    (select id, session_id, timestamp_offset, fps, gpu_temp, cpu_temp, gpu_load, cpu_load, user_id
       from ordered order by timestamp_offset desc, id desc limit 1)
    union all
    (select id, session_id, timestamp_offset, fps, gpu_temp, cpu_temp, gpu_load, cpu_load, user_id
       from ordered order by fps asc, timestamp_offset asc limit 1)
    union all
    (select id, session_id, timestamp_offset, fps, gpu_temp, cpu_temp, gpu_load, cpu_load, user_id
       from ordered order by fps desc, timestamp_offset asc limit 1)
  )
  select id, session_id, timestamp_offset, fps, gpu_temp, cpu_temp, gpu_load, cpu_load, user_id
  from (
    select * from min_per_bucket
    union
    select * from extras
  ) combined
  order by timestamp_offset asc, id asc;
$func$;

grant execute on function public.fps_samples_downsampled(uuid, integer) to authenticated;