"""PyPI release spacing, without network access or the country model."""

from datetime import datetime, timedelta, timezone
from http.client import IncompleteRead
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


def files(hours_ago, kinds=("bdist_wheel", "sdist")):
    time = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return [{"upload_time_iso_8601": time, "packagetype": kind} for kind in kinds]


class SpacingTests(unittest.TestCase):
    def publishes(self, version, releases, catching_up=False):
        number = cadence.parse(version)
        return cadence.decide(number, catching_up, lambda: releases, NOW)[0]

    def test_highest_version_sets_the_clock(self):
        # 2.10.0 is higher than 2.9.0, and a later maintenance upload, a
        # version without files and a pre-release don't count.
        releases = {
            "2.9.0": files(9),
            "2.10.0": files(7),
            "2.2.4": files(1),
            "2.11.0": [],
            "2.12.0rc1": files(1),
        }
        self.assertEqual(cadence.newest(releases), ((2, 10, 0), files(7)))
        self.assertTrue(self.publishes("2.13.0", releases))

    def test_six_hour_boundary(self):
        for hours, due in ((0, False), (5.99, False), (6, True), (30, True)):
            releases = {"2.1.0": files(hours)}
            self.assertEqual(self.publishes("2.1.1", releases), due, hours)
        self.assertTrue(self.publishes("2.1.1", {}))

    def test_first_file_sets_the_clock(self):
        upload = files(6, ["bdist_wheel"]) + files(5, ["sdist"])
        self.assertTrue(self.publishes("2.1.1", {"2.1.0": upload}))

    def test_publish_latest_version_does_not_wait(self):
        self.assertTrue(self.publishes("2.1.1", {"2.1.0": files(1)}, True))

    def test_never_uploads_an_older_version(self):
        for catching_up in (False, True):
            self.assertFalse(
                self.publishes("2.9.0", {"2.10.0": files(30)}, catching_up)
            )

    def test_finishes_an_upload_that_stopped_halfway(self):
        self.assertTrue(self.publishes("2.1.0", {"2.1.0": files(0, ["sdist"])}))

    def test_second_of_two_releases_waits_for_the_first(self):
        releases = {"2.1.0": files(7)}
        self.assertTrue(self.publishes("2.1.1", releases))
        releases["2.1.1"] = files(0)
        self.assertFalse(self.publishes("2.1.2", releases))

    def test_publishes_when_pypi_cannot_be_read(self):
        def fail(error):
            raise error

        unreadable = {
            "unreachable": lambda: fail(OSError("unreachable")),
            "cut short": lambda: fail(IncompleteRead(b"{", 9)),
            "no time": lambda: {"2.1.0": [{"packagetype": "sdist"}]},
            "bad time": lambda: {"2.1.0": [{"upload_time_iso_8601": "today"}]},
            "no list": lambda: None,
        }
        for case, read in unreadable.items():
            publish, reason = cadence.decide((2, 1, 1), False, read, NOW)
            self.assertTrue(publish, case)
            self.assertIn("unreadable", reason, case)


class CatchUpTests(unittest.TestCase):
    def catch_up(self, runs, jobs, releases, immediately=False):
        """Return the jobs re-run, for (run, its Publish job's result) pairs."""
        reruns = []

        def gh(*arguments):
            path = arguments[-1]
            if path.endswith("/rerun"):
                self.assertEqual(arguments[:2], ("--method", "POST"))
                reruns.append(int(path.split("/")[-2]))
                return ""
            if "/workflows/push.yaml/runs" in path:
                return json.dumps({"workflow_runs": runs})
            if "/jobs?" in path:
                run_id = int(re.search(r"runs/(\d+)/jobs", path)[1])
                return json.dumps({"jobs": self.jobs(run_id, jobs.get(run_id))})
            sha = path.rpartition("=")[2]
            return f'[project]\nversion = "{sha}"\n'

        with (
            patch.object(cadence, "gh", gh),
            patch.object(cadence, "read_releases", lambda: releases),
            patch.object(cadence, "datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = NOW
            cadence.catch_up("owner/repo", immediately)
        return reruns

    @staticmethod
    def jobs(run_id, publish):
        jobs = [{"id": run_id * 10, "name": "Lint", "conclusion": "success"}]
        if publish:
            conclusion = None if publish == "running" else publish
            job = {"id": run_id * 10 + 1, "name": "Publish", "conclusion": conclusion}
            jobs.append(job)
        return jobs

    @staticmethod
    def release(run_id, version, status="completed"):
        # The stub reads the version back from the commit id.
        return {
            "id": run_id,
            "display_title": cadence.RELEASE_TITLE,
            "status": status,
            "head_sha": version,
            "html_url": f"run {run_id}",
        }

    def test_reruns_the_newest_tested_release_once_due(self):
        merge = self.release(9, "2.3.0") | {"display_title": "Fix a credit (#1)"}
        # Either a first run or a re-run of a test: neither has reached Publish.
        testing = self.release(8, "2.3.0", "in_progress")
        failed_a_test = self.release(7, "2.2.9")
        runs = [merge, testing, failed_a_test, self.release(6, "2.2.8")]
        jobs = {9: "skipped", 7: "skipped", 6: "success"}
        old, recent = {"2.2.7": files(6)}, {"2.2.7": files(5)}
        self.assertEqual(self.catch_up(runs, jobs, old), [61])
        self.assertEqual(self.catch_up(runs, jobs, recent), [])
        self.assertEqual(self.catch_up(runs, jobs, recent, True), [61])

    def test_leaves_a_version_that_pypi_has_or_has_passed(self):
        runs = [self.release(6, "2.2.8")]
        for version in ("2.2.8", "2.2.10"):
            releases = {version: files(30)}
            self.assertEqual(
                self.catch_up(runs, {6: "success"}, releases, True), [], version
            )

    def test_retries_a_failed_upload(self):
        runs = [self.release(7, "2.2.9"), self.release(6, "2.2.8")]
        jobs = {7: "failure", 6: "success"}
        self.assertEqual(self.catch_up(runs, jobs, {"2.2.7": files(9)}), [71])
        # With one of the two files missing, it doesn't wait six hours.
        for kind in ("bdist_wheel", "sdist"):
            releases = {"2.2.9": files(1, [kind])}
            self.assertEqual(self.catch_up(runs, jobs, releases), [71], kind)

    def test_leaves_an_upload_in_progress(self):
        runs = [self.release(7, "2.2.9", "in_progress"), self.release(6, "2.2.8")]
        jobs = {7: "running", 6: "success"}
        self.assertEqual(self.catch_up(runs, jobs, {"2.2.7": files(9)}, True), [])

    def test_fails_when_no_release_has_passed(self):
        with self.assertRaises(SystemExit) as stopped:
            self.catch_up([self.release(6, "2.2.8")], {6: "skipped"}, {})
        self.assertIn("100 runs", str(stopped.exception))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        workflows = ROOT / ".github/workflows"
        self.push = (workflows / "push.yaml").read_text()
        self.publish = re.search(
            r"^  Publish:\n(.*?)(?=^  [A-Za-z]|\Z)", self.push, re.MULTILINE | re.DOTALL
        )[1]
        self.latest = (workflows / "publish-latest.yaml").read_text()

    def test_publish_decides_alone_and_before_it_builds(self):
        self.assertIn("\n    concurrency: pypi-publish\n", self.publish)
        _, check, after = self.publish.partition("        id: spacing\n")
        self.assertTrue(check)
        run, *steps = re.split(r"^      - ", after, flags=re.MULTILINE)
        self.assertEqual(run, "        run: python .github/release_cadence.py\n")
        self.assertIn("gh-action-pypi-publish", steps[-1])
        for step in steps:
            self.assertIn("if: steps.spacing.outputs.publish == 'true'\n", step)

    def test_rerunning_publish_reruns_nothing_else(self):
        self.assertIsNone(re.search(r"^    needs:.*\bPublish\b", self.push, re.M))

    def test_catch_up_runs_only_on_main(self):
        self.assertIn("github.ref == 'refs/heads/main'", self.latest)


if __name__ == "__main__":
    unittest.main()
