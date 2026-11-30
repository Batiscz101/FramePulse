from __future__ import annotations

import unittest

from framepulse_agent.metrics import FrameAggregator, Sample


class FrameAggregatorTests(unittest.TestCase):
    def test_basic_sample_and_metrics(self) -> None:
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        for _ in range(100):
            aggregator.add_frame(10.0)

        samples = aggregator.samples()
        self.assertEqual(len(samples), 1)
        self.assertEqual(samples[0], Sample(0.0, 100.0))

        metrics = aggregator.metrics()
        self.assertEqual(metrics.frame_count, 100)
        self.assertAlmostEqual(metrics.duration_seconds, 1.0, places=3)
        self.assertAlmostEqual(metrics.avg_fps, 100.0, places=3)
        self.assertAlmostEqual(metrics.min_fps, 100.0, places=3)
        self.assertAlmostEqual(metrics.max_fps, 100.0, places=3)
        self.assertTrue(metrics.is_usable)

    def test_warmup_frames_are_ignored(self) -> None:
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.5)
        for _ in range(100):
            aggregator.add_frame(10.0)

        self.assertEqual(aggregator.frame_count(), 50)
        self.assertAlmostEqual(aggregator.duration_seconds(), 0.5, places=3)

        aggregator.finish()
        samples = aggregator.samples()
        self.assertEqual(len(samples), 1)
        self.assertEqual(samples[0].offset, 0.0)
        self.assertAlmostEqual(samples[0].fps, 100.0, places=3)

        metrics = aggregator.metrics()
        self.assertAlmostEqual(metrics.avg_fps, 100.0, places=3)
        self.assertAlmostEqual(metrics.duration_seconds, 0.5, places=3)
        self.assertAlmostEqual(metrics.total_seconds, 1.0, places=3)

    def test_samples_carry_telemetry(self) -> None:
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        aggregator.set_telemetry(gpu_temp=55.5, cpu_temp=61.0, gpu_load=12.0, cpu_load=33.0)
        for _ in range(100):
            aggregator.add_frame(10.0)

        samples = aggregator.samples()
        self.assertEqual(len(samples), 1)
        self.assertEqual(samples[0].gpu_temp, 55.5)
        self.assertEqual(samples[0].cpu_temp, 61.0)
        self.assertEqual(samples[0].gpu_load, 12.0)
        self.assertEqual(samples[0].cpu_load, 33.0)

    def test_samples_without_telemetry_default_to_none(self) -> None:
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        for _ in range(100):
            aggregator.add_frame(10.0)
        self.assertIsNone(aggregator.samples()[0].gpu_temp)
        self.assertIsNone(aggregator.samples()[0].cpu_load)

    def test_one_percent_low(self) -> None:
        aggregator = FrameAggregator(sample_seconds=60.0, warmup_seconds=0.0)
        for _ in range(99):
            aggregator.add_frame(5.0)
        aggregator.add_frame(100.0)

        metrics = aggregator.metrics()
        self.assertEqual(metrics.frame_count, 100)
        self.assertAlmostEqual(metrics.min_fps, 10.0, places=3)
        self.assertGreater(metrics.avg_fps, 150.0)

    def test_live_fps_returns_last_sample_fps(self) -> None:
        # Regression: live_fps() used to subscript the Sample dataclass
        # (`sample[1]`), which raised and crashed the monitoring loop.
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        self.assertIsNone(aggregator.live_fps())

        for _ in range(100):
            aggregator.add_frame(10.0)

        self.assertAlmostEqual(aggregator.live_fps(), 100.0, places=3)

    def test_live_fps_from_open_bucket(self) -> None:
        aggregator = FrameAggregator(sample_seconds=60.0, warmup_seconds=0.0)
        for _ in range(100):
            aggregator.add_frame(10.0)
        aggregator.add_frame(20.0)

        live = aggregator.live_fps()
        self.assertIsNotNone(live)
        self.assertGreater(live, 0.0)

    def test_max_fps_uses_best_sample(self) -> None:
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        for _ in range(100):
            aggregator.add_frame(10.0)  # 100 FPS
        for _ in range(200):
            aggregator.add_frame(5.0)  # 200 FPS

        metrics = aggregator.metrics()
        self.assertAlmostEqual(metrics.max_fps, 200.0, places=3)
        self.assertEqual(len(aggregator.samples()), 2)

    def test_invalid_frames_are_ignored(self) -> None:
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        self.assertFalse(aggregator.add_frame(0.0))
        self.assertFalse(aggregator.add_frame(-5.0))
        self.assertFalse(aggregator.add_frame(20_000.0))
        self.assertEqual(aggregator.frame_count(), 0)

        metrics = aggregator.metrics()
        self.assertFalse(metrics.is_usable)
        self.assertFalse(metrics.as_session_values()["duration_seconds"])

    def test_unfinished_sample_needs_minimum_fill(self) -> None:
        aggregator = FrameAggregator(sample_seconds=2.0, warmup_seconds=0.0)
        aggregator.add_frame(10.0)  # the remainder is too short
        aggregator.finish()
        self.assertEqual(aggregator.samples(), [])

    def test_one_percent_and_point_one_percent_lows_from_raw_frames(self) -> None:
        """[1.2.2] Real 1% low and 0.1% low from measured PresentMon frametimes."""
        aggregator = FrameAggregator(sample_seconds=60.0, warmup_seconds=0.0)
        # 998 perfect 5 ms frames + 1 slow 50 ms + 1 very slow 100 ms frame.
        for _ in range(998):
            aggregator.add_frame(5.0)
        aggregator.add_frame(50.0)
        aggregator.add_frame(100.0)

        metrics = aggregator.metrics()
        self.assertEqual(metrics.frame_count, 1000)

        # 1% low: mean of worst 1% frame times (10 frames incl. both slow ones).
        # worst 10 = 9x5 + one slow... ordered reverse: 100,50,5,5,...; count=10.
        ordered = sorted([100.0, 50.0] + [5.0] * 998, reverse=True)[:10]
        expected_1 = 1000.0 / (sum(ordered) / len(ordered))
        self.assertAlmostEqual(metrics.low_1pct, expected_1, places=3)
        self.assertAlmostEqual(metrics.min_fps, expected_1, places=3)

        # 0.1% low: mean of worst 0.1% frame times (at least one frame).
        expected_01 = 1000.0 / 100.0  # the single worst frame (100 ms)
        self.assertAlmostEqual(metrics.low_0_1pct, expected_01, places=3)
        self.assertLess(metrics.low_0_1pct, metrics.low_1pct)
        self.assertLess(metrics.low_1pct, metrics.avg_fps)

        values = metrics.as_session_values()
        self.assertEqual(values["low_1pct"], round(metrics.low_1pct, 2))
        self.assertEqual(values["low_0_1pct"], round(metrics.low_0_1pct, 2))

    def test_unusable_sessions_are_not_saved(self) -> None:
        """[1.1.2] No valid FPS / active rendering -> not usable."""
        aggregator = FrameAggregator(sample_seconds=1.0, warmup_seconds=0.0)
        self.assertFalse(aggregator.metrics().is_usable)
        for _ in range(100):
            aggregator.add_frame(10.0)
        self.assertTrue(aggregator.metrics().is_usable)

    def test_session_values_rounding(self) -> None:
        aggregator = FrameAggregator(sample_seconds=10.0, warmup_seconds=0.0)
        for _ in range(3):
            aggregator.add_frame(16.0)

        values = aggregator.metrics().as_session_values()
        self.assertEqual(values["duration_seconds"], 0)
        self.assertIn("avg_fps", values)
        self.assertIn("min_fps", values)
        self.assertIn("max_fps", values)


if __name__ == "__main__":
    unittest.main()
