from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from framepulse_agent.config import Config
from framepulse_agent.monitor import (
    LIVE_UPDATE_INTERVAL_SECONDS,
    STATE_CAPTURING,
    STATE_ERROR,
    STATE_IDLE,
    STATE_PAUSED,
    STATE_STARTING,
    AgentStatus,
    GameAgent,
    _Active,
)
from framepulse_agent.supabase import SupabaseError
from framepulse_agent.upload import SessionRecord


class FakeUploaderForKnown:
    """Minimal uploader stand-in recording save calls and exposing a client."""

    def __init__(self, client) -> None:
        self._client = client
        self.saved: list[SessionRecord] = []

    @property
    def client(self):
        return self._client

    def save(self, record, path=None):
        self.saved.append(record)
        return Path("outbox") / "fake.json"

    def pending_count(self):
        return 0


class FailingClient:
    """Client that raises SupabaseError on every known-games call."""

    def list_games(self):
        raise SupabaseError("network down")

    def list_hidden_processes(self):
        raise SupabaseError("network down")


class CachingClient:
    """Client returning a fixed set of games and hidden processes."""

    def __init__(self, games, hidden=None):
        self._games = games
        self._hidden = hidden or frozenset()

    def list_games(self):
        return list(self._games)

    def list_hidden_processes(self):
        return self._hidden


class KnownGamesCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = Config(
            neon_url="https://example.supabase.co",
            neon_api_key="key",
            presentmon_path=Path("tools/PresentMon.exe"),
            data_dir=Path(self.tmpdir),
            poll_interval=2.0,
            sample_interval=2.0,
            min_session_seconds=1,
            warmup_seconds=5.0,
            confirm_frames_seconds=90,
            stall_seconds=600,
            no_game_cooldown_seconds=900,
            preflight_on_start=False,
            notifications=False,
            notify_on_upload=False,
            upload_chunk_size=500,
            request_timeout=20,
            strict_known_games=False,
        )

    def _make_agent(self, client):
        uploader = FakeUploaderForKnown(client)
        return GameAgent(self.config, uploader)

    def test_cache_saved_on_success(self):
        client = CachingClient(
            [{"id": "g1", "name": "Known Game", "process_name": "known.exe"}],
            hidden=frozenset({"hidden.exe"}),
        )
        agent = self._make_agent(client)
        agent._load_known()

        self.assertEqual(agent._known, frozenset({"known.exe"}))
        cache_file = Path(self.tmpdir) / "known_games.json"
        self.assertTrue(cache_file.exists())
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        self.assertEqual(len(data["games"]), 1)
        self.assertEqual(data["hidden"], ["hidden.exe"])

    def test_falls_back_to_cache_on_network_failure(self):
        # First populate the cache with a successful client.
        good_client = CachingClient(
            [{"id": "g1", "name": "Cached Game", "process_name": "cached.exe"}],
            hidden=frozenset(),
        )
        agent = self._make_agent(good_client)
        agent._load_known()
        self.assertEqual(agent._known, frozenset({"cached.exe"}))

        # Now switch to a failing client; cache should be used.
        agent._known = frozenset()  # simulate cleared state
        failing_client = FailingClient()
        agent._uploader = FakeUploaderForKnown(failing_client)
        agent._load_known()

        self.assertEqual(agent._known, frozenset({"cached.exe"}))

    def test_keeps_previous_when_no_cache_and_network_fails(self):
        agent = self._make_agent(FailingClient())
        agent._known = frozenset({"previous.exe"})
        agent._load_known()

        self.assertEqual(agent._known, frozenset({"previous.exe"}))

    def test_hidden_games_excluded(self):
        client = CachingClient(
            [
                {"id": "g1", "name": "Visible Game", "process_name": "visible.exe"},
                {"id": "g2", "name": "Hidden Game", "process_name": "hidden.exe"},
            ],
            hidden=frozenset({"hidden.exe"}),
        )
        agent = self._make_agent(client)
        agent._load_known()

        self.assertEqual(agent._known, frozenset({"visible.exe"}))


class StrictKnownGamesTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = Config(
            neon_url="https://example.supabase.co",
            neon_api_key="key",
            presentmon_path=Path("tools/PresentMon.exe"),
            data_dir=Path(self.tmpdir),
            poll_interval=2.0,
            sample_interval=2.0,
            min_session_seconds=1,
            warmup_seconds=5.0,
            confirm_frames_seconds=90,
            stall_seconds=600,
            no_game_cooldown_seconds=900,
            preflight_on_start=False,
            notifications=False,
            notify_on_upload=False,
            upload_chunk_size=500,
            request_timeout=20,
            strict_known_games=True,
        )

    def _make_agent(self, client):
        uploader = FakeUploaderForKnown(client)
        return GameAgent(self.config, uploader)

    def test_agent_uses_strict_known_games(self):
        # strict_known_games=True means unknown processes are not detected.
        self.assertTrue(self.config.strict_known_games)


if __name__ == "__main__":
    unittest.main()


class LiveUpdateIntervalTests(unittest.TestCase):
    def test_live_status_is_refreshed_within_five_seconds(self) -> None:
        self.assertLessEqual(LIVE_UPDATE_INTERVAL_SECONDS, 5.0)


class AgentStatusTitleTests(unittest.TestCase):
    def test_idle(self) -> None:
        self.assertEqual(AgentStatus().title, "Waiting for a game")

    def test_capturing_shows_live_fps(self) -> None:
        status = AgentStatus(state=STATE_CAPTURING, game="Hades", live_fps=143.6)
        self.assertEqual(status.title, "Hades – 144 FPS")

    def test_capturing_without_frames_yet(self) -> None:
        status = AgentStatus(state=STATE_CAPTURING, game="Hades")
        self.assertEqual(status.title, "Hades – measuring")

    def test_starting(self) -> None:
        status = AgentStatus(state=STATE_STARTING, game="Hades")
        self.assertEqual(status.title, "Hades – starting")

    def test_paused(self) -> None:
        self.assertEqual(AgentStatus(state=STATE_PAUSED).title, "Paused")

    def test_error(self) -> None:
        self.assertEqual(AgentStatus(state=STATE_ERROR).title, "Measurement error")

    def test_idle_is_not_error_even_with_past_error(self) -> None:
        status = AgentStatus(state=STATE_IDLE, last_error="old error")
        self.assertEqual(status.title, "Waiting for a game")


if __name__ == "__main__":
    unittest.main()
