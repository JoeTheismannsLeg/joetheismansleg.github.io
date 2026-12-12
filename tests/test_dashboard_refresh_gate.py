"""Verify the NFL scoreboard gate for scheduled dashboard refreshes."""

from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch

from scripts import dashboard_refresh_gate

KICKOFF = datetime(2026, 12, 12, 1, 15, tzinfo=timezone.utc)


class TestDashboardRefreshGate(TestCase):
    """Cover game-time buffers and the scoreboard outage fallback."""

    def test_in_refresh_window(self):
        """Include buffers and extended live games for regular and postseason play."""
        cases = [
            (-31, "pre", 2, False),
            (-30, "pre", 2, True),
            (0, "in", 2, True),
            (300, "post", 2, True),
            (301, "post", 2, False),
            (360, "in", 2, True),
            (-15, "pre", 3, True),
            (0, "in", 1, False),
        ]
        for minutes, state, season_type, expected in cases:
            with self.subTest(minutes=minutes, state=state, season_type=season_type):
                event = {
                    "date": KICKOFF.isoformat(),
                    "season": {"type": season_type},
                    "status": {"type": {"state": state}},
                }
                now = KICKOFF + timedelta(minutes=minutes)
                self.assertEqual(dashboard_refresh_gate.in_refresh_window(event, now), expected)

    def test_refresh_on_scoreboard_failure(self):
        """Keep score updates running if the scoreboard request fails."""
        with patch.object(dashboard_refresh_gate, "urlopen", side_effect=TimeoutError):
            self.assertTrue(dashboard_refresh_gate.active())
