"""PyPI release spacing, without network access or the country model."""

from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "release_cadence", ROOT / ".github/release_cadence.py"
)
cadence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cadence)

NOW = datetime(2026, 12, 15, 18, tzinfo=timezone.utc)


def files(hours_ago):
    time = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return [{"upload_time_iso_8601": time}]


class SpacingTests(unittest.TestCase):
    def test_highest_version_sets_the_clock(self):
        # 2.10.0 is higher than 2.9.0, and a later maintenance upload or a
        # version without files doesn't count.
        releases = {
            "2.9.0": files(9),
            "2.10.0": files(7),
            "2.2.4": files(1),
            "2.11.0": [],
            "2.12.0rc1": files(1),
        }
        self.assertEqual(cadence.newest(releases)[0], (2, 10, 0))
        self.assertTrue(cadence.is_due(releases, NOW))

    def test_six_hour_boundary(self):
        for hours, due in ((0, False), (5.99, False), (6, True), (30, True)):
            self.assertEqual(cadence.is_due({"2.1.0": files(hours)}, NOW), due, hours)
        self.assertTrue(cadence.is_due({}, NOW))

    def test_only_a_first_attempt_waits(self):
        recent = {"2.1.0": files(1)}
        self.assertFalse(cadence.decide(1, lambda: recent, NOW)[0])
        self.assertTrue(cadence.decide(2, lambda: recent, NOW)[0])

    def test_publishes_when_pypi_cannot_be_read(self):
        def fail():
            raise OSError("unreachable")

        self.assertTrue(cadence.decide(1, fail, NOW)[0])


class CatchUpTests(unittest.TestCase):
    def run_catch_up(self, runs, jobs, releases, immediately=False):
        calls = []

        def gh(*arguments):
            calls.append(arguments)
            path = arguments[-1]
            if path.endswith("/rerun"):
                return ""
            if "/workflows/push.yaml/runs" in path:
                return json.dumps({"workflow_runs": runs})
            if "/jobs?" in path:
                run_id = int(re.search(r"runs/(\d+)/jobs", path)[1])
                return json.dumps({"jobs": jobs[run_id]})
            sha = path.rpartition("=")[2]
            return f'[project]\nversion = "{sha}"\n'

        with (
            patch.object(cadence, "gh", gh),
            patch.object(cadence, "read_releases", lambda: releases),
            patch.object(cadence, "datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = NOW
            message = cadence.catch_up("owner/repo", immediately)
        reruns = [call[-1] for call in calls if call[-1].endswith("/rerun")]
        return message, reruns

    @staticmethod
    def release(run_id, version, status="completed", attempt=1):
        # The stub reads the version back from the commit id.
        return {
            "id": run_id,
            "display_title": cadence.RELEASE_TITLE,
            "status": status,
            "run_attempt": attempt,
            "head_sha": version,
            "html_url": f"run {run_id}",
        }

    @staticmethod
    def spacing(job_id, conclusion="success"):
        return [
            {"id": job_id - 1, "name": "Publish", "conclusion": "skipped"},
            {"id": job_id, "name": cadence.CADENCE_JOB, "conclusion": conclusion},
        ]

    def test_reruns_the_newest_tested_release_once_due(self):
        merge = self.release(9, "2.3.0") | {"display_title": "Fix a credit (#1)"}
        testing = self.release(8, "2.3.0", status="in_progress")
        failed = self.release(7, "2.2.9")
        runs = [merge, testing, failed, self.release(6, "2.2.8")]
        jobs = {7: self.spacing(71, "skipped"), 6: self.spacing(61)}
        old, recent = {"2.2.7": files(6)}, {"2.2.7": files(5)}
        rerun = ["repos/owner/repo/actions/jobs/61/rerun"]
        self.assertEqual(self.run_catch_up(runs, jobs, old)[1], rerun)
        self.assertEqual(self.run_catch_up(runs, jobs, recent)[1], [])
        self.assertEqual(self.run_catch_up(runs, jobs, recent, True)[1], rerun)

    def test_never_publishes_a_version_pypi_has_passed(self):
        runs, jobs = [self.release(6, "2.2.8")], {6: self.spacing(61)}
        for version in ("2.2.8", "2.2.10"):
            result = self.run_catch_up(runs, jobs, {version: files(30)}, True)
            self.assertEqual(result[1], [], version)

    def test_retries_a_failed_upload_instead_of_an_older_version(self):
        runs = [self.release(7, "2.2.9", attempt=2), self.release(6, "2.2.8")]
        jobs = {7: self.spacing(71), 6: self.spacing(61)}
        jobs[7][0]["conclusion"] = "failure"
        result = self.run_catch_up(runs, jobs, {"2.2.7": files(9)})
        self.assertEqual(result[1], ["repos/owner/repo/actions/jobs/71/rerun"])

    def test_waits_for_a_rerun_in_progress(self):
        runs = [
            self.release(7, "2.2.9", status="in_progress", attempt=2),
            self.release(6, "2.2.8"),
        ]
        result = self.run_catch_up(
            runs, {6: self.spacing(61)}, {"2.2.7": files(9)}, True
        )
        self.assertEqual(result[1], [])


class WorkflowTests(unittest.TestCase):
    def test_publish_waits_for_the_tests_and_the_spacing_job(self):
        push = (ROOT / ".github/workflows/push.yaml").read_text()
        jobs = {
            name: re.search(
                rf"^  {name}:\n(.*?)(?=^  [A-Za-z]|\Z)", push, re.MULTILINE | re.DOTALL
            )[1]
            for name in ("Cadence", "Publish")
        }
        needs = {
            name: re.search(r"^    needs: \[(.*)\]$", text, re.MULTILINE)[1].split(", ")
            for name, text in jobs.items()
        }
        self.assertEqual(needs["Publish"], [*needs["Cadence"], "Cadence"])
        self.assertIn(f"name: {cadence.CADENCE_JOB}\n", jobs["Cadence"])
        self.assertIn("needs.Cadence.outputs.publish == 'true'", jobs["Publish"])
        # Re-running Cadence must re-run only Publish.
        dependents = re.findall(r"^    needs:.*\bCadence\b.*$", push, re.MULTILINE)
        self.assertEqual(len(dependents), 1)


if __name__ == "__main__":
    unittest.main()
