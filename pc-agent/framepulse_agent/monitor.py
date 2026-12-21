"""State machine of the agent: game detection, measurement via PresentMon,
session saving.

It runs in a single worker thread that checks windows and measurement state
every 2 seconds. The tray only reads `GameAgent.status()` and sends commands
(pause, queue flush, quit) – it never blocks.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from framepulse_agent import sensors
from framepulse_agent.capture import (
    CaptureFailure,
    PresentMonCapture,
    classify_failure,
    failure_from_exception,
)
from framepulse_agent.config import Config, normalize_exe
from framepulse_agent.icons import icon_data_uri
from framepulse_agent.detection import (
    GameCandidate,
    choose_candidate,
    enumerate_windows,
    game_window_facts,
    process_alive,
    process_create_time,
)
from framepulse_agent.metrics import FpsMetrics, FrameAggregator
from framepulse_agent.naming import derive_game_name
from framepulse_agent.sensors import TelemetryCollector
from framepulse_agent.settings_reader import read_game_settings
from framepulse_agent.supabase import LIVE_STATUS_ID, SupabaseError
from framepulse_agent.upload import SessionRecord, Uploader, build_record

LOG = logging.getLogger(__name__)

STATE_IDLE = "idle"
STATE_STARTING = "starting"
STATE_CAPTURING = "capturing"
STATE_PAUSED = "paused"
STATE_ERROR = "error"

# How often to refresh the list of known games from Supabase.
KNOWN_REFRESH_SECONDS = 600.0

# How often to recalculate the file count in the outbox.
PENDING_REFRESH_SECONDS = 5.0

# How often the "právě hraji" live status is refreshed during a session.
LIVE_UPDATE_INTERVAL_SECONDS = 5.0

# `_live_update(is_playing=true)` is suppressed when no new frame arrived within
# this window – a hanging process / launcher / anti-cheat must not keep
# refreshing `updated_at` while nothing is actually rendering.
LIVE_FRAME_FRESH_SECONDS = 15.0

Notifier = Callable[[str, str], None]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class AgentStatus:
    """Immutable status snapshot for the tray (read from another thread)."""

    state: str = STATE_IDLE
    game: str | None = None
    process_name: str | None = None
    live_fps: float | None = None
    samples: int = 0
    session_seconds: float = 0.0
    pending_uploads: int = 0
    last_upload: str | None = None
    last_error: str | None = None
    paused: bool = False

    @property
    def title(self) -> str:
        """Short description for the tooltip and the first menu item."""
        if self.state == STATE_CAPTURING and self.game:
            if self.live_fps:
                return f"{self.game} – {self.live_fps:.0f} FPS"
            return f"{self.game} – measuring"
        if self.state == STATE_STARTING and self.game:
            return f"{self.game} – starting"
        if self.state == STATE_PAUSED:
            return "Paused"
        if self.state == STATE_ERROR:
            return "Measurement error"
        return "Waiting for a game"


@dataclass
class _Active:
    """Work-in-progress session (modified only by the worker thread)."""

    pid: int
    process_name: str
    exe_path: str
    title: str
    create_time: float | None
    started_at: datetime
    aggregator: FrameAggregator
    start_monotonic: float
    capture: PresentMonCapture | None = None
    confirmed: bool = False
    last_frame_at: float | None = None
    last_frame_count: int = 0
    presentmon_retries: int = 0
    # Game facts (v1.2.0): window size, display mode, graphics API,
    # key graphics settings and telemetry samples.
    resolution: str | None = None
    display_mode: str | None = None
    graphics_api: str | None = None
    game_settings: dict[str, Any] | None = None
    telemetry: TelemetryCollector = field(default_factory=TelemetryCollector)
    live_update_at: float = 0.0


class GameAgent:
    """Watches windows, starts PresentMon and saves finished sessions."""

    def __init__(
        self,
        config: Config,
        uploader: Uploader,
        *,
        notifier: Notifier | None = None,
    ) -> None:
        self._config = config
        self._uploader = uploader
        self._notifier = notifier

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._paused = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

        # Probe the sensor sources once at start (nvidia-smi path, Windows
        # CPU-temperature sources) so later reads can skip unavailable tools.
        sensors.probe_startup_sensors()

        self._active: _Active | None = None
        self._state = STATE_IDLE
        self._blocked: dict[str, float] = {}
        self._known: frozenset[str] = frozenset()
        self._known_loaded_at = 0.0
        self._known_loading = False
        self._startup_issue: CaptureFailure | None = None

        # `is_playing=false` could not be confirmed by the server; retried in
        # later `_run` ticks until it succeeds.
        self._pending_idle_sync = False

        self._last_error: str | None = None
        self._last_upload: str | None = None
        self._pending = 0
        self._pending_at = 0.0

        self._status = AgentStatus()

    # -- public API (tray) --------------------------------------------------

    def set_startup_issue(self, issue: CaptureFailure | None) -> None:
        self._startup_issue = issue
        if issue is not None:
            self._last_error = issue.message
            self._state = STATE_ERROR

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="game-agent", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        """Stops watching; the work-in-progress session is saved to the outbox."""
        self._stop_event.set()
        self._wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)
            if thread.is_alive():
                LOG.warning("The agent worker thread did not exit in time.")

    def toggle_pause(self) -> bool:
        """Returns True if the agent is paused after the call."""
        if self._paused.is_set():
            self._paused.clear()
            with self._lock:
                if self._state == STATE_PAUSED:
                    self._state = STATE_IDLE
            LOG.info("Measurement resumed.")
        else:
            self._paused.set()
            with self._lock:
                if self._state != STATE_ERROR:
                    self._state = STATE_PAUSED
            LOG.info("Measurement paused.")
        self._wake.set()
        self._publish()
        return self._paused.is_set()

    @property
    def paused(self) -> bool:
        return self._paused.is_set()

    def flush_outbox(self) -> None:
        """Sends waiting sessions in the background (the tray must not freeze)."""
        threading.Thread(
            target=self._flush_worker, name="outbox-flush", daemon=True
        ).start()

    def status(self) -> AgentStatus:
        with self._lock:
            return self._status

    # -- worker thread -----------------------------------------------------

    def _run(self) -> None:
        LOG.info("Watching games started (interval %.1f s).", self._config.poll_interval)
        # No game is playing – clear any stale "právě hraji" state from before.
        self._live_status_idle()
        # We load the game list and the queue in the background so the first detection doesn't wait on the network.
        self._refresh_known(force=True)

        pending = self._uploader.pending_count()
        if pending:
            LOG.info("Waiting %s sessions in the queue, trying to send.", pending)
            self.flush_outbox()

        while not self._stop_event.is_set():
            try:
                if self._paused.is_set():
                    if self._active is not None:
                        self._finish_active("pozastaveno")
                    self._publish()
                    self._sleep(self._config.poll_interval)
                    self._retry_pending_idle_sync()
                    continue
                self._tick()
            except Exception:
                LOG.exception("Error in the monitoring loop")
                self._last_error = "Unexpected agent error (details in the log)."
                self._publish()
            self._sleep(self._config.poll_interval)
            self._retry_pending_idle_sync()

        self._finish_active("agent exit", try_upload=False)
        self._retry_pending_idle_sync()
        LOG.info("Game watching stopped.")

    def _retry_pending_idle_sync(self) -> None:
        """Re-send `is_playing=false` in later ticks until the server confirms it."""
        if self._pending_idle_sync and self._active is None:
            self._live_status_idle()

    def _sleep(self, seconds: float) -> None:
        self._wake.wait(seconds)
        self._wake.clear()

    def _tick(self) -> None:
        with self._lock:
            active = self._active

        if active is None:
            self._maybe_start()
        else:
            self._monitor(active)

        self._publish()

    # -- measurement start --------------------------------------------------------

    def _maybe_start(self) -> None:
        if time.monotonic() - self._known_loaded_at > KNOWN_REFRESH_SECONDS:
            self._refresh_known()

        now = time.monotonic()
        self._blocked = {exe: until for exe, until in self._blocked.items() if until > now}

        candidate = choose_candidate(
            enumerate_windows(),
            known_processes=self._known,
            ignore_processes=self._config.ignore_processes,
            force_games=self._config.force_games,
            own_pids=frozenset({os.getpid()}),
            blocked=self._blocked,
            now=now,
            strict_known_games=self._config.strict_known_games,
        )
        if candidate is None:
            return

        self._begin_session(candidate)

    def _begin_session(self, candidate: GameCandidate) -> None:
        name = derive_game_name(candidate.process_name, candidate.title)
        LOG.info(
            "Game detected: %s (%s, pid %s, window %.0f %%)",
            name,
            candidate.process_name,
            candidate.pid,
            candidate.area_ratio * 100,
        )

        aggregator = FrameAggregator(
            sample_seconds=self._config.sample_interval,
            warmup_seconds=self._config.warmup_seconds,
        )
        # Universal per-game facts: window size and display mode, plus the
        # game's key graphics settings read from its config files.
        resolution, display_mode = game_window_facts(candidate.pid)
        active = _Active(
            pid=candidate.pid,
            process_name=candidate.process_name,
            exe_path=candidate.exe_path,
            title=candidate.title,
            create_time=process_create_time(candidate.pid),
            started_at=datetime.now(timezone.utc),
            aggregator=aggregator,
            start_monotonic=time.monotonic(),
            resolution=resolution,
            display_mode=display_mode,
            game_settings=read_game_settings(),
        )

        capture = PresentMonCapture(
            exe_path=self._config.presentmon_path,
            process_id=candidate.pid,
            on_frame=aggregator.add_frame,
            session_name="FramePulseAgent",
            application=candidate.process_name,
        )

        try:
            capture.start()
        except OSError as exc:
            failure = failure_from_exception(exc)
            LOG.error("PresentMon failed to start: %s", failure.message)
            self._block(candidate.process_name)
            self._set_error(failure.message)
            self._notify("FramePulse", failure.message)
            # PresentMon could not start – make sure no stale "právě hraji" remains.
            self._live_status_idle()
            return

        active.capture = capture
        with self._lock:
            self._active = active
            self._state = STATE_STARTING

        # Announce the live session ("právě hraji").
        self._live_status(active, is_playing=True)

    # -- measurement progress -------------------------------------------------------

    def _monitor(self, active: _Active) -> None:
        capture = active.capture
        if capture is None:
            self._finish_active("without capture")
            return

        now = time.monotonic()
        frames = capture.frames_received

        if frames != active.last_frame_count:
            active.last_frame_count = frames
            active.last_frame_at = now
            if not active.confirmed and frames > 0:
                active.confirmed = True
                with self._lock:
                    self._state = STATE_CAPTURING
                name = derive_game_name(active.process_name, active.title)
                LOG.info("Measurement confirmed: %s", name)
                self._notify("FramePulse", f"Measuring game {name}.")

        if not process_alive(active.pid, active.create_time):
            LOG.info("Process %s exited.", active.process_name)
            self._finish_active("process exited")
            return

        if not capture.running:
            # PresentMon exited even though the process is alive – usually a permission error.
            capture.stop(grace_seconds=1.0)
            if frames == 0:
                # Jednorázový restart PresentMonu předtím, než relaci vzdáme.
                if active.presentmon_retries == 0:
                    active.presentmon_retries += 1
                    LOG.info(
                        "PresentMon exited with 0 frames, retrying once for %s (pid %s).",
                        active.process_name,
                        active.pid,
                    )
                    try:
                        active.capture = PresentMonCapture(
                            exe_path=self._config.presentmon_path,
                            process_id=active.pid,
                            on_frame=active.aggregator.add_frame,
                            session_name="FramePulseAgentRetry",
                            application=active.process_name,
                        )
                        active.capture.start()
                        return
                    except OSError as exc:
                        failure = failure_from_exception(exc)
                        LOG.error("PresentMon retry failed to start: %s", failure.message)
                        self._handle_failure(active, failure)
                        return
                    except Exception:
                        LOG.exception("PresentMon retry failed unexpectedly")
                        self._handle_failure(active, classify_failure(capture.stderr_text))
                        return
                failure = classify_failure(capture.stderr_text)
                LOG.error("PresentMon failed: %s", failure.message)
                self._handle_failure(active, failure)
                return
            self._finish_active("PresentMon exited")
            return

        # The graphics API comes directly from the PresentMon output.
        if capture.graphics_api:
            active.graphics_api = capture.graphics_api

        elapsed = now - active.start_monotonic

        if not active.confirmed and elapsed > self._config.confirm_frames_seconds:
            LOG.info(
                "PresentMon captured no frames for %s in %.0f s – not a game.",
                active.process_name,
                elapsed,
            )
            self._block(active.process_name)
            self._finish_active("no frames")
            return

        if active.confirmed and active.last_frame_at is not None:
            if now - active.last_frame_at > self._config.stall_seconds:
                LOG.info(
                    "Frames stopped arriving for %.0f s, closing the session.",
                    now - active.last_frame_at,
                )
                self._finish_active("frames stopped")
                return

        # Live refresh ONLY while a game is actually rendering: process alive,
        # capture running, confirmed, and a new frame within
        # LIVE_FRAME_FRESH_SECONDS. Otherwise `is_playing=true` would keep
        # refreshing `updated_at` on a hanging process / launcher / anti-cheat.
        frames_fresh = (
            active.confirmed
            and active.last_frame_at is not None
            and (now - active.last_frame_at) <= LIVE_FRAME_FRESH_SECONDS
        )
        if frames_fresh and (now - active.live_update_at) >= LIVE_UPDATE_INTERVAL_SECONDS:
            active.live_update_at = now
            self._live_update(active)

    def _handle_failure(self, active: _Active, failure: CaptureFailure) -> None:
        elapsed = time.monotonic() - active.start_monotonic
        # The process ran long enough to qualify as a session, but PresentMon
        # produced no frames – save a zero-FPS record with the reason instead
        # of letting the session silently vanish.
        if elapsed >= self._config.min_session_seconds:
            self._finish_zero_fps(active, failure.message)
            return

        self._block(active.process_name)
        with self._lock:
            self._active = None
            self._state = STATE_ERROR
        # Measurement failed – clear "právě hraji" reliably too.
        self._live_status(active, is_playing=False)
        self._live_status_idle()
        self._last_error = failure.message
        self._notify("Measurement failed", failure.message)

    def _finish_zero_fps(self, active: _Active, reason: str) -> None:
        """Saves a zero-FPS session record when PresentMon captured no frames
        despite the process running long enough to qualify as a session.

        The session does not disappear silently: it is uploaded (or queued)
        with avg/min/max FPS = 0 and a `note` explaining why no samples exist.
        """
        name = derive_game_name(active.process_name, active.title)
        total_seconds = time.monotonic() - active.start_monotonic
        LOG.warning(
            "Session %s ran %.1f s but PresentMon returned 0 FPS samples (%s) – saving zero-FPS record.",
            name,
            total_seconds,
            reason,
        )

        try:
            if active.capture is not None:
                active.capture.stop(grace_seconds=1.0)
        except Exception:
            LOG.exception("Failed to stop PresentMon capture for zero-FPS session %s", name)

        zero_metrics = FpsMetrics(
            avg_fps=0.0,
            min_fps=0.0,
            max_fps=0.0,
            duration_seconds=0.0,
            frame_count=0,
            sample_count=0,
            total_seconds=total_seconds,
            low_1pct=0.0,
            low_0_1pct=0.0,
        )
        icon = icon_data_uri(active.exe_path)
        record = build_record(
            process_name=active.process_name,
            name=name,
            started_at=active.started_at,
            metrics=zero_metrics,
            samples=[],
            icon=icon,
            resolution=active.resolution,
            display_mode=active.display_mode,
            graphics_api=active.graphics_api,
            game_settings=active.game_settings,
            gpu_temp_avg=None,
            gpu_temp_max=None,
            gpu_load_avg=None,
            cpu_temp_avg=None,
            cpu_temp_max=None,
            cpu_load_avg=None,
            thermal_throttling=False,
            thermal_throttling_reason=None,
            note=f"0 FPS samples: {reason}",
        )
        with self._lock:
            self._active = None
            self._state = STATE_IDLE

        threading.Thread(
            target=self._submit_record,
            args=(record,),
            name="session-upload",
            daemon=True,
        ).start()

        LOG.info("Zero-FPS session %s: %.1f s, 0 frames (%s).", name, total_seconds, reason)
        self._publish()
        # Clear "právě hraji" – the session is over.
        self._live_status(active, is_playing=False)
        self._live_status_idle()

    # -- session finish -----------------------------------------------------

    def _finish_active(
        self,
        reason: str,
        *,
        try_upload: bool = True,
    ) -> None:
        with self._lock:
            active = self._active
            self._active = None
            if self._state in (STATE_STARTING, STATE_CAPTURING):
                self._state = STATE_IDLE

        if active is None:
            return

        try:
            if active.capture is not None:
                active.capture.stop()

            active.aggregator.finish()
            metrics = active.aggregator.metrics()
            telemetry = active.telemetry.summary()

            # PresentMon never confirmed active rendering (no frames within
            # confirm_frames_seconds) – discard regardless of how long it ran.
            if not active.confirmed:
                LOG.info(
                    "Session discarded (%s): not confirmed (no frames within confirm_frames_seconds).",
                    reason,
                )
                self._publish()
                return

            total_seconds = metrics.total_seconds
            min_session = self._config.min_session_seconds

            # Too short to be a session at all – discard without a record.
            if total_seconds < min_session:
                LOG.info(
                    "Session discarded (%s): %.1f s total, below min_session_seconds %.1f s.",
                    reason,
                    total_seconds,
                    min_session,
                )
                self._publish()
                return

            # Long enough, but PresentMon produced no usable FPS samples.
            # Save a zero-FPS record with a note explaining why, instead of
            # letting the session silently vanish.
            if not metrics.is_usable:
                name = derive_game_name(active.process_name, active.title)
                LOG.warning(
                    "Session %s ran %.1f s but has 0 usable FPS samples (%s) – saving zero-FPS record.",
                    name,
                    total_seconds,
                    reason,
                )
                zero_metrics = FpsMetrics(
                    avg_fps=0.0,
                    min_fps=0.0,
                    max_fps=0.0,
                    duration_seconds=metrics.duration_seconds,
                    frame_count=0,
                    sample_count=0,
                    total_seconds=total_seconds,
                    low_1pct=0.0,
                    low_0_1pct=0.0,
                )
                icon = icon_data_uri(active.exe_path)
                record = build_record(
                    process_name=active.process_name,
                    name=name,
                    started_at=active.started_at,
                    metrics=zero_metrics,
                    samples=[],
                    icon=icon,
                    resolution=active.resolution,
                    display_mode=active.display_mode,
                    graphics_api=active.graphics_api,
                    game_settings=active.game_settings,
                    gpu_temp_avg=None,
                    gpu_temp_max=None,
                    gpu_load_avg=None,
                    cpu_temp_avg=None,
                    cpu_temp_max=None,
                    cpu_load_avg=None,
                    thermal_throttling=False,
                    thermal_throttling_reason=None,
                    note=f"0 usable FPS samples: {reason}",
                )
                with self._lock:
                    self._active = None
                    self._state = STATE_IDLE

                # Není potvrzená hra – nechceme ji upřednostňovat v budoucí detekci.
                if try_upload:
                    threading.Thread(
                        target=self._submit_record,
                        args=(record,),
                        name="session-upload",
                        daemon=True,
                    ).start()
                else:
                    try:
                        self._uploader.save(record)
                        LOG.info("Zero-FPS session %s saved to the queue on exit.", record.name)
                    except OSError:
                        LOG.exception("Failed to save zero-FPS session %s to the queue.", record.name)

                LOG.info("Zero-FPS session %s: %.1f s, 0 frames (%s).", name, total_seconds, reason)
                self._publish()
                return

            name = derive_game_name(active.process_name, active.title)
            # Real game icon extracted from the running executable (fallback: none).
            icon = icon_data_uri(active.exe_path)

            # Thermal throttling detection (v1.4.0)
            thermal_throttling = False
            thermal_throttling_reason: str | None = None
            if self._config.thermal_gpu_temp_threshold > 0 or self._config.thermal_cpu_temp_threshold > 0:
                thermal_throttling, thermal_throttling_reason = active.telemetry.detect_thermal_throttling(
                    gpu_temp_threshold=self._config.thermal_gpu_temp_threshold,
                    cpu_temp_threshold=self._config.thermal_cpu_temp_threshold,
                    drop_threshold_percent=self._config.thermal_drop_threshold_percent,
                )

            record = build_record(
                process_name=active.process_name,
                name=name,
                started_at=active.started_at,
                metrics=metrics,
                samples=active.aggregator.samples(),
                icon=icon,
                resolution=active.resolution,
                display_mode=active.display_mode,
                graphics_api=active.graphics_api,
                game_settings=active.game_settings,
                gpu_temp_avg=telemetry.get("gpu_temp_avg"),
                gpu_temp_max=telemetry.get("gpu_temp_max"),
                gpu_load_avg=telemetry.get("gpu_load_avg"),
                cpu_temp_avg=telemetry.get("cpu_temp_avg"),
                cpu_temp_max=telemetry.get("cpu_temp_max"),
                cpu_load_avg=telemetry.get("cpu_load_avg"),
                thermal_throttling=thermal_throttling,
                thermal_throttling_reason=thermal_throttling_reason,
            )
            self._known = self._known | {normalize_exe(active.process_name)}

            # End-of-session notification check (v1.4.0)
            if self._config.notify_on_thermal and try_upload:
                self._check_end_of_session_notifications(record, metrics, active.telemetry)

            if try_upload:
                threading.Thread(
                    target=self._submit_record,
                    args=(record,),
                    name="session-upload",
                    daemon=True,
                ).start()
            else:
                try:
                    self._uploader.save(record)
                    LOG.info("Session %s saved to the queue on exit.", record.name)
                except OSError:
                    LOG.exception("Failed to save session %s to the queue.", record.name)

            LOG.info(
                "Session %s: %.1f s, average %.1f FPS, 1%% low %.1f FPS, %s samples (%s).",
                name,
                metrics.duration_seconds,
                metrics.avg_fps,
                metrics.min_fps,
                metrics.sample_count,
                reason,
            )
            self._publish()
        finally:
            # The game is over (or the agent is exiting): the live status must
            # never stay "právě hraji" – even when the session was too short,
            # the save failed or an exception interrupted the flow. `is_playing`
            # is set to false and then a clean idle row is written; failures set
            # `_pending_idle_sync` and are retried in later `_run` ticks.
            self._live_status(active, is_playing=False)
            self._live_status_idle()

    # -- end-of-session notifications (v1.4.0) ----------------------------------

    def _check_end_of_session_notifications(
        self,
        record: SessionRecord,
        metrics: FpsMetrics,
        telemetry: TelemetryCollector,
    ) -> None:
        """Checks if a notification should be shown after a session ends."""
        if not self._config.notifications or not self._notifier:
            return

        # Get thermal summary for temperature checks
        thermal_summary = telemetry.get_thermal_summary()
        gpu_temp_max = thermal_summary.get("gpu_temp_max")
        cpu_temp_max = thermal_summary.get("cpu_temp_max")

        notifications: list[str] = []

        # Check GPU temperature limit
        if gpu_temp_max is not None and gpu_temp_max >= self._config.notify_gpu_temp_limit:
            notifications.append(f"GPU temperature reached {gpu_temp_max:.0f}°C")

        # Check CPU temperature limit
        if cpu_temp_max is not None and cpu_temp_max >= self._config.notify_cpu_temp_limit:
            notifications.append(f"CPU temperature reached {cpu_temp_max:.0f}°C")

        # Check 1% low drop from historical average
        # For now, we use the current session's 1% low as baseline.
        # In the future, this could fetch historical data from Supabase.
        if metrics.low_1pct > 0:
            # We don't have historical average yet, so skip this check for now.
            # TODO: Fetch historical 1% low average from Supabase for this game.
            pass

        if notifications:
            message = f"{record.name}: " + "; ".join(notifications)
            self._notify("FramePulse – Session Ended", message)

    # -- live status ("právě hraji") -----------------------------------------

    def _live_status_idle(self) -> bool:
        """Marks the live status row as not playing (agent startup/exit).

        Reliable: returns True only when the server accepted `is_playing=false`.
        On failure sets `_pending_idle_sync`; `_retry_pending_idle_sync` retries
        it in later `_run` ticks until it succeeds. Never raises.
        """
        row = {
            "id": LIVE_STATUS_ID,
            "is_playing": False,
            "current_fps": None,
            "gpu_temp": None,
            "cpu_temp": None,
            "gpu_load": None,
            "cpu_load": None,
            "resolution": None,
            "graphics_api": None,
            "game_name": None,
            "process_name": None,
            "started_at": None,
            "updated_at": _utc_now_iso(),
        }
        try:
            confirmed = self._uploader.client.upsert_live_status(row)
        except Exception as exc:
            LOG.warning("Clearing live status failed, retrying in later ticks: %s", exc)
            self._pending_idle_sync = True
            return False
        if confirmed is False:
            LOG.warning("Clearing live status not confirmed, retrying in later ticks.")
            self._pending_idle_sync = True
            return False
        self._pending_idle_sync = False
        return True

    def _live_status(
        self,
        active: _Active,
        *,
        is_playing: bool,
        current_fps: float | None = None,
        gpu_temp: float | None = None,
        cpu_temp: float | None = None,
        gpu_load: float | None = None,
        cpu_load: float | None = None,
    ) -> None:
        """Writes the singleton `live_status` row (id = 'default')."""
        row: dict[str, Any] = {
            "id": LIVE_STATUS_ID,
            "is_playing": is_playing,
            "game_name": derive_game_name(active.process_name, active.title),
            "process_name": active.process_name,
            "started_at": active.started_at.astimezone(timezone.utc).isoformat(timespec="seconds"),
            # The current data is zeroed once the session is over.
            "current_fps": current_fps if is_playing else None,
            "gpu_temp": gpu_temp if is_playing else None,
            "cpu_temp": cpu_temp if is_playing else None,
            "gpu_load": gpu_load if is_playing else None,
            "cpu_load": cpu_load if is_playing else None,
            "resolution": active.resolution if is_playing else None,
            "graphics_api": active.graphics_api if is_playing else None,
            "updated_at": _utc_now_iso(),
        }
        try:
            self._uploader.client.upsert_live_status(row)
        except SupabaseError as exc:
            LOG.warning("Live status update failed: %s", exc)

    def _live_update(self, active: _Active) -> None:
        """Refreshes the live status during a session (~every 8 s)."""
        try:
            gpu = sensors.read_gpu_stats()
        except Exception:
            LOG.debug("GPU reading failed", exc_info=True)
            gpu = None
        try:
            cpu = sensors.read_cpu_stats()
        except Exception:
            LOG.debug("CPU reading failed", exc_info=True)
            cpu = None

        telemetry = {
            "gpu_temp": gpu.temp_c if gpu is not None else None,
            "cpu_temp": cpu.temp_c if cpu is not None else None,
            "gpu_load": gpu.load_percent if gpu is not None else None,
            "cpu_load": cpu.load_percent if cpu is not None else None,
        }
        active.telemetry.record(gpu, cpu)
        active.aggregator.set_telemetry(**telemetry)
        self._live_status(
            active,
            is_playing=True,
            current_fps=active.aggregator.live_fps(),
            **telemetry,
        )

    # -- helpers -------------------------------------------------------------

    def _submit_record(self, record: SessionRecord) -> None:
        """The upload runs outside the detection loop so a network outage does not delay measurement."""
        ok = self._uploader.submit(record)
        with self._lock:
            if ok:
                self._last_error = None
                self._last_upload = f"{record.name} – {record.avg_fps:.0f} FPS"
            else:
                self._last_error = self._uploader.last_error

        if ok and self._config.notify_on_upload:
            self._notify(
                "FramePulse",
                f"Saved: {record.name}, {record.avg_fps:.0f} FPS average.",
            )
        self._publish()

    def _flush_worker(self) -> None:
        try:
            uploaded, failed = self._uploader.flush()
        except Exception:
            LOG.exception("Queue flush failed")
            return
        if uploaded:
            self._last_error = None
        self._publish()
        if uploaded and failed == 0:
            self._notify("FramePulse", f"Sent from the queue: {uploaded} session(s).")

    def _refresh_known(self, force: bool = False) -> None:
        now = time.monotonic()
        if self._known_loading:
            return
        if not force and now - self._known_loaded_at < KNOWN_REFRESH_SECONDS:
            return

        self._known_loading = True
        self._known_loaded_at = now
        threading.Thread(target=self._load_known, name="known-games", daemon=True).start()

    def _known_cache_path(self) -> Path:
        return self._config.data_dir / "known_games.json"

    def _save_known_cache(self, games: list[dict[str, Any]], hidden: frozenset[str]) -> None:
        try:
            payload = {
                "games": games,
                "hidden": sorted(hidden),
            }
            tmp = self._known_cache_path().with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._known_cache_path())
        except OSError:
            LOG.debug("Could not write known-games cache to %s", self._known_cache_path())

    def _load_known_cache(self) -> tuple[list[dict[str, Any]], frozenset[str]] | None:
        try:
            data = json.loads(self._known_cache_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        games = data.get("games", []) if isinstance(data, dict) else []
        hidden = frozenset(data.get("hidden", [])) if isinstance(data, dict) else frozenset()
        return games, hidden

    def _load_known(self) -> None:
        games: list[dict[str, Any]] = []
        hidden: frozenset[str] = frozenset()
        loaded = False
        try:
            games = self._uploader.client.list_games()
            hidden = self._uploader.client.list_hidden_processes()
            self._save_known_cache(games, hidden)
            loaded = True
        except SupabaseError as exc:
            LOG.warning("Failed to load the game list from server: %s", exc)
            cached = self._load_known_cache()
            if cached is not None:
                games, hidden = cached
                loaded = True
                LOG.info("Using cached known-games list (%s games, %s hidden).", len(games), len(hidden))
            else:
                LOG.warning("No known-games cache available; keeping previous list.")
        except Exception:
            LOG.exception("Failed to load the game list")
            cached = self._load_known_cache()
            if cached is not None:
                games, hidden = cached
                loaded = True
                LOG.info("Using cached known-games list (%s games, %s hidden).", len(games), len(hidden))
        finally:
            self._known_loading = False

        if not loaded:
            return

        known = {
            normalize_exe(str(game.get("process_name") or ""))
            for game in games
            if game.get("process_name")
        }
        # Exclude hidden games from the known list so they won't be measured again
        known = {exe for exe in known if exe not in hidden}
        self._known = frozenset(name for name in known if name)
        LOG.debug("Known games: %s", ", ".join(sorted(self._known)) or "–")

    def _block(self, process_name: str) -> None:
        exe = normalize_exe(process_name)
        if not exe:
            return
        self._blocked[exe] = time.monotonic() + self._config.no_game_cooldown_seconds
        LOG.info(
            "Process %s will not be measured for %s s.",
            exe,
            int(self._config.no_game_cooldown_seconds),
        )

    def _set_error(self, message: str) -> None:
        with self._lock:
            self._state = STATE_ERROR
            self._last_error = message
        self._publish()

    def _notify(self, title: str, message: str) -> None:
        if not self._config.notifications or self._notifier is None:
            return
        try:
            self._notifier(title, message)
        except Exception:
            LOG.debug("Failed to show the notification", exc_info=True)

    def _publish(self) -> None:
        now = time.monotonic()
        if now - self._pending_at > PENDING_REFRESH_SECONDS:
            self._pending = self._uploader.pending_count()
            self._pending_at = now

        with self._lock:
            active = self._active
            state = self._state
            if self._paused.is_set() and state != STATE_ERROR:
                state = STATE_PAUSED

            if active is None:
                status = AgentStatus(
                    state=state,
                    pending_uploads=self._pending,
                    last_upload=self._last_upload,
                    last_error=self._last_error,
                    paused=self._paused.is_set(),
                )
            else:
                name = derive_game_name(active.process_name, active.title)
                status = AgentStatus(
                    state=state,
                    game=name,
                    process_name=active.process_name,
                    live_fps=active.aggregator.live_fps() if active.confirmed else None,
                    samples=len(active.aggregator.samples()),
                    session_seconds=active.aggregator.duration_seconds(),
                    pending_uploads=self._pending,
                    last_upload=self._last_upload,
                    last_error=self._last_error,
                    paused=self._paused.is_set(),
                )
            self._status = status
