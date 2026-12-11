"""Unit tests for nagoyalib.pipeline_xray."""

from __future__ import annotations

import math
import unittest

from nagoyalib.pipeline_xray import pipeline_xray


class PipelineXrayTests(unittest.TestCase):
    def test_identifies_critical_bottleneck_and_shadowed_parallel_job(self) -> None:
        jobs = {
            "lint": {"needs": [], "duration_s": 10.0},
            "slow-build": {"needs": [], "duration_s": 80.0},
            "package": {"needs": ["lint", "slow-build"], "duration_s": 20.0},
        }
        res = pipeline_xray(jobs)
        self.assertAlmostEqual(res["total_duration_s"], 100.0, places=6)
        self.assertEqual(res["critical_jobs"], ["slow-build", "package"])
        self.assertEqual(res["shadowed_jobs"], ["lint"])
        self.assertAlmostEqual(res["slack_s"]["lint"], 70.0, places=6)

    def test_invalid_inputs_and_cycle_rejected(self) -> None:
        with self.assertRaises(ValueError):
            pipeline_xray({})
        with self.assertRaises(ValueError):
            pipeline_xray({"a": {"needs": ["missing"], "duration_s": 1.0}})
        with self.assertRaises(ValueError):
            pipeline_xray({"a": {"needs": [], "duration_s": math.nan}})
        with self.assertRaises(ValueError):
            pipeline_xray({"a": {"needs": ["b"], "duration_s": 1.0}, "b": {"needs": ["a"], "duration_s": 1.0}})


if __name__ == "__main__":
    unittest.main()
