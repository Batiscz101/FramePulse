"""Assembling the session record and sending it to the data endpoint (with an offline queue)."""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

from framepulse_agent.metrics import FpsMetrics, Sample
from framepulse_agent.supabase import SupabaseClient, SupabaseError, is_duplicate

LOG = logging.getLogger(__name__)


@dataclass
class SessionRecord:
    process_name: str
    name: str
    played_at: str
    avg_fps: float
    min_fps: float
    max_fps: float
    duration_seconds: int
    samples: list[dict[str, Any]] = field(default_factory=list)
    session_id: str | None = None
    # Game facts captured during the session (v1.2.0).
    resolution: str | None = None
    display_mode: str | None = None
    graphics_api: str | None = None
    game_settings: dict[str, Any] | None = None
    # Telemetry averages over the session (v1.2.0).
    gpu_temp_avg: float | None = None
    gpu_temp_max: float | None = None
    gpu_load_avg: float | None = None
    cpu_temp_avg: float | None = None
    cpu_temp_max: float | None = None
    cpu_load_avg: float | None = None
    # Real 1% low / 0.1% low computed from raw PresentMon frame times (v1.3.0).
    low_1pct: float | None = None
    low_0_1pct: float | None = None
    # Game icon extracted from the .exe (PNG data URI, v1.3.0).
    icon: str | None = None
    # Thermal throttling detection (v1.4.0).
    thermal_throttling: bool = False
    thermal_throttling_reason: str | None = None
    # Human-readable reason saved when a session could not produce FPS samples
    # (e.g. "PresentMon returned no frames: access denied"), or None.
    note: str | None = None

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SessionRecord":
        return cls(
            process_name=str(data["process_name"]),
            name=str(data["name"]),
            played_at=str(data["played_at"]),
            avg_fps=float(data.get("avg_fps", 0)),
            min_fps=float(data.get("min_fps", 0)),
            max_fps=float(data.get("max_fps", 0)),
            duration_seconds=int(data.get("duration_seconds", 0)),
            samples=[dict(item) for item in data.get("samples", [])],
            session_id=data.get("session_id"),
            resolution=data.get("resolution"),
            display_mode=data.get("display_mode"),
            graphics_api=data.get("graphics_api"),
            game_settings=data.get("game_settings"),
            gpu_temp_avg=data.get("gpu_temp_avg"),
            gpu_temp_max=data.get("gpu_temp_max"),
            gpu_load_avg=data.get("gpu_load_avg"),
            cpu_temp_avg=data.get("cpu_temp_avg"),
            cpu_temp_max=data.get("cpu_temp_max"),
            cpu_load_avg=data.get("cpu_load_avg"),
            low_1pct=data.get("low_1pct"),
            low_0_1pct=data.get("low_0_1pct"),
            icon=data.get("icon"),
            thermal_throttling=bool(data.get("thermal_throttling", False)),
            thermal_throttling_reason=data.get("thermal_throttling_reason"),
            note=data.get("note"),
        )


def _round_opt(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(float(value), digits)


def build_record(
    *,
    process_name: str,
    name: str,
    started_at: datetime,
    metrics: FpsMetrics,
    samples: Iterable[Sample],
    resolution: str | None = None,
    display_mode: str | None = None,
    graphics_api: str | None = None,
    game_settings: dict[str, Any] | None = None,
    gpu_temp_avg: float | None = None,
    gpu_temp_max: float | None = None,
    gpu_load_avg: float | None = None,
    cpu_temp_avg: float | None = None,
    cpu_temp_max: float | None = None,
    cpu_load_avg: float | None = None,
    icon: str | None = None,
    thermal_throttling: bool = False,
    thermal_throttling_reason: str | None = None,
    note: str | None = None,
) -> SessionRecord:
    """Converts measured data to a row for `sessions` + bodies for `fps_samples`."""
    played_at = started_at.astimezone(timezone.utc).isoformat(timespec="seconds")
    values = metrics.as_session_values()

    return SessionRecord(
        process_name=process_name,
        name=name,
        played_at=played_at,
        avg_fps=float(values["avg_fps"]),
        min_fps=float(values["min_fps"]),
        max_fps=float(values["max_fps"]),
        duration_seconds=int(values["duration_seconds"]),
        low_1pct=float(values.get("low_1pct", values["min_fps"])),
        low_0_1pct=float(values.get("low_0_1pct", 0.0)),
        icon=icon,
        thermal_throttling=thermal_throttling,
        thermal_throttling_reason=thermal_throttling_reason,
        note=note,
        samples=[
            {
                "timestamp_offset": int(round(float(sample.offset))),
                "fps": round(float(sample.fps), 2),
                "gpu_temp": _round_opt(sample.gpu_temp),
                "cpu_temp": _round_opt(sample.cpu_temp),
                "gpu_load": _round_opt(sample.gpu_load),
                "cpu_load": _round_opt(sample.cpu_load),
            }
            for sample in samples
        ],
        resolution=resolution,
        display_mode=display_mode,
        graphics_api=graphics_api,
        game_settings=game_settings,
        gpu_temp_avg=gpu_temp_avg,
        gpu_temp_max=gpu_temp_max,
        gpu_load_avg=gpu_load_avg,
        cpu_temp_avg=cpu_temp_avg,
        cpu_temp_max=cpu_temp_max,
        cpu_load_avg=cpu_load_avg,
    )


def chunked(items: Iterable[Any], size: int) -> Iterator[list[Any]]:
    batch: list[Any] = []
    for item in items:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


class Uploader:
    """Saves sessions to Supabase; on outage, holds them in `outbox/` and tries again.

    The write is idempotent: sessions and games have pre-generated UUIDs,
    samples are deleted before insertion and inserted with
    `resolution=ignore-duplicates`.
    """

    def __init__(
        self,
        client: SupabaseClient,
        outbox_dir: Path,
        chunk_size: int = 500,
    ) -> None:
        self._client = client
        self._outbox = Path(outbox_dir)
        self._outbox.mkdir(parents=True, exist_ok=True)
        self._chunk_size = max(1, chunk_size)
        self.last_error: str | None = None

    # -- public API ---------------------------------------------------------

    @property
    def client(self) -> SupabaseClient:
        return self._client

    def pending_count(self) -> int:
        try:
            return sum(1 for _ in self._outbox.glob("*.json"))
        except OSError:
            return 0

    def submit(self, record: SessionRecord) -> bool:
        """Tries to send the session; on error leaves it in the queue. Never raises."""
        path = self.save(record)
        try:
            self._upload(record, path)
        except SupabaseError as exc:
            self.last_error = str(exc)
            LOG.error(
                "Session upload failed for %s (%s): %s. Remains in the queue: %s",
                record.name,
                record.process_name,
                exc,
                path.name,
            )
            return False
        except Exception:
            self.last_error = "Unexpected error during session upload."
            LOG.exception("Unexpected error during session upload for %s (%s)", record.name, record.process_name)
            return False

        self.last_error = None
        self._delete(path)
        return True

    def flush(self) -> tuple[int, int]:
        """Tries to send all waiting sessions. Returns (successes, errors)."""
        uploaded = 0
        failed = 0

        for path in sorted(self._outbox.glob("*.json")):
            try:
                record = SessionRecord.from_dict(
                    json.loads(path.read_text(encoding="utf-8"))
                )
            except (OSError, ValueError, KeyError, TypeError):
                LOG.exception("Corrupted file in the queue: %s", path.name)
                failed += 1
                continue

            try:
                self._upload(record, path)
            except SupabaseError as exc:
                failed += 1
                self.last_error = str(exc)
                LOG.warning(
                    "Queue: %s (%s) still waiting: %s",
                    path.name,
                    getattr(record, "name", "?"),
                    exc,
                )
            except Exception:
                failed += 1
                LOG.exception("Queue: unexpected error with %s", path.name)
            else:
                uploaded += 1
                self._delete(path)

        if uploaded:
            LOG.info("Sent from the queue: %s session(s).", uploaded)
        return uploaded, failed

    def save(self, record: SessionRecord, path: Path | None = None) -> Path:
        self._outbox.mkdir(parents=True, exist_ok=True)
        target = path or (
            self._outbox / f"{int(time.time() * 1000):013d}-{uuid.uuid4().hex[:8]}.json"
        )
        temp = target.with_suffix(".json.tmp")
        temp.write_text(record.to_json(), encoding="utf-8")
        temp.replace(target)
        return target

    # -- internal -------------------------------------------------------------

    def _upload(self, record: SessionRecord, path: Path) -> None:
        game = self._client.find_game(record.process_name)

        if game is None:
            created = self._client.create_game(
                record.name, record.process_name, icon=record.icon
            )
            if created is None:
                game = self._client.find_game(record.process_name)
            else:
                game = created
        elif record.icon and not (game.get("icon") or ""):
            # Backfill the real game icon onto an existing game row.
            try:
                self._client.update_game_icon(str(game["id"]), record.icon)
            except SupabaseError as exc:
                LOG.debug("Could not update game icon: %s", exc)

        if not game or not game.get("id"):
            raise SupabaseError(
                f"Could not create game '{record.name}' or find it in the games table."
            )

        game_id = str(game["id"])

        if record.session_id is None:
            record.session_id = str(uuid.uuid4())

        # Write the id before anything is sent – a retry then never creates a duplicate.
        self.save(record, path)

        self._client.create_session(
            session_id=record.session_id,
            game_id=game_id,
            played_at=record.played_at,
            avg_fps=round(record.avg_fps, 2),
            min_fps=round(record.min_fps, 2),
            max_fps=round(record.max_fps, 2),
            duration_seconds=int(record.duration_seconds),
            low_1pct=None if record.low_1pct is None else round(record.low_1pct, 2),
            low_0_1pct=None if record.low_0_1pct is None else round(record.low_0_1pct, 2),
            resolution=record.resolution,
            display_mode=record.display_mode,
            graphics_api=record.graphics_api,
            game_settings=record.game_settings,
            gpu_temp_avg=record.gpu_temp_avg,
            gpu_temp_max=record.gpu_temp_max,
            gpu_load_avg=record.gpu_load_avg,
            cpu_temp_avg=record.cpu_temp_avg,
            cpu_temp_max=record.cpu_temp_max,
            cpu_load_avg=record.cpu_load_avg,
            thermal_throttling=record.thermal_throttling,
            thermal_throttling_reason=record.thermal_throttling_reason,
            note=record.note,
        )

        # Idempotent sample write: old rows are deleted before insertion.
        # Ensure timestamp_offset is a strictly increasing int so integer DB
        # columns and the (session_id, timestamp_offset) unique index never reject a batch.
        rows: list[dict[str, Any]] = []
        prev_offset: int | None = None
        for sample in record.samples:
            offset = max(0, int(round(float(sample["timestamp_offset"]))))
            if prev_offset is not None and offset <= prev_offset:
                offset = prev_offset + 1
            prev_offset = offset
            rows.append(
                {
                    "session_id": record.session_id,
                    "timestamp_offset": offset,
                    "fps": float(sample["fps"]),
                    "gpu_temp": sample.get("gpu_temp"),
                    "cpu_temp": sample.get("cpu_temp"),
                    "gpu_load": sample.get("gpu_load"),
                    "cpu_load": sample.get("cpu_load"),
                }
            )

        for attempt in (1, 2):
            try:
                self._client.delete_samples(record.session_id)
                for batch in chunked(rows, self._chunk_size):
                    self._client.insert_samples(batch)
                break
            except SupabaseError as exc:
                if attempt == 1 and is_duplicate(exc):
                    LOG.warning(
                        "Samples of session %s already partially exist, rewriting.",
                        record.session_id,
                    )
                    continue
                raise

        LOG.info(
            "Uploaded: %s (%s) – %s samples, average %.1f FPS",
            record.name,
            record.process_name,
            len(rows),
            record.avg_fps,
        )

    def _delete(self, path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            LOG.warning("Failed to delete the queue file: %s", path)
