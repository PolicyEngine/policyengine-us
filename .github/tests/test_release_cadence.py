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


def files(hours_ago, kinds=("bdist_wheel", "sdist")):
    time = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return [{"upload_time_iso_8601": time, "packagetype": kind} for kind in kinds]


def release(version, publish="success", status="completed", actor="policyengine[bot]"):
    """A release run, with its Publish job's conclusion, or None for no such job."""
    run_id = cadence.parse(version)[-1]
    run = {
        "id": run_id,
        "display_title": cadence.RELEASE_TITLE,
        "status": status,
        "head_sha": version,  # The stub reads the version back from the commit.
        "html_url": f"run {run_id}",
        "triggering_actor": {"login": actor},
    }
    return run, publish


class PublishLatestTests(unittest.TestCase):
    def reruns(self, releases, pypi, immediately=False):
        """Return the versions whose Publish job the script re-runs."""
        requested = []

        def gh(*arguments):
            path = arguments[-1]
            if path.endswith("/rerun"):
                self.assertEqual(arguments[:2], ("--method", "POST"))
                requested.append(int(path.split("/")[-2]))
                return ""
            if "/workflows/push.yaml/runs?branch=main" in path:
                return json.dumps({"workflow_runs": [run for run, _ in releases]})
            if "/jobs?" in path:
                run_id = int(re.search(r"runs/(\d+)/jobs", path)[1])
                publish = next(job for run, job in releases if run["id"] == run_id)
                lint = {"id": -run_id, "name": "Lint", "conclusion": "success"}
                pages = [{"jobs": [lint]}, {"jobs": []}]
                if publish:
                    conclusion = None if publish == "running" else publish
                    job = {"id": run_id, "name": "Publish", "conclusion": conclusion}
                    pages[1]["jobs"].append(job)
                return json.dumps(pages)
            return f'[project]\nversion = "{path.rpartition("=")[2]}"\n'

        with (
            patch.object(cadence, "gh", gh),
            patch.object(cadence, "read_releases", lambda: pypi),
            patch.object(cadence, "datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = NOW
            cadence.publish_latest("owner/repo", immediately)
        return requested

    def test_waits_until_an_upload_is_due(self):
        for hours, due in ((0, []), (4.99, []), (5, [8]), (30, [8])):
            pypi = {"2.2.7": files(hours)}
            self.assertEqual(self.reruns([release("2.2.8")], pypi), due, hours)

    def test_by_hand_it_does_not_wait(self):
        pypi = {"2.2.7": files(0)}
        self.assertEqual(self.reruns([release("2.2.8")], pypi, True), [8])

    def test_first_file_sets_the_clock(self):
        upload = files(5, ["bdist_wheel"]) + files(1, ["sdist"])
        self.assertEqual(self.reruns([release("2.2.8")], {"2.2.7": upload}), [8])

    def test_highest_version_sets_the_clock(self):
        # 2.10.0 is higher than 2.9.0. A later maintenance upload, a version
        # without files and a pre-release don't count.
        pypi = {
            "2.9.0": files(1),
            "2.10.0": files(7),
            "2.2.4": files(1),
            "2.11.0": [],
            "2.12.0rc1": files(1),
        }
        self.assertEqual(cadence.newest(pypi), ((2, 10, 0), files(7)))
        self.assertEqual(self.reruns([release("2.13.5")], pypi), [5])
        self.assertEqual(self.reruns([release("2.9.5")], pypi, True), [])

    def test_takes_the_newest_tested_release(self):
        merge, _ = release("2.3.9")
        merge["display_title"] = "Fix a credit (#1)"
        releases = [
            (merge, "success"),
            release("2.3.8", None, "in_progress"),
            release("2.3.7", "skipped"),  # It failed a test.
            release("2.3.6", "cancelled"),
            release("2.3.5"),
            release("2.3.4"),
        ]
        self.assertEqual(self.reruns(releases, {"2.3.3": files(9)}), [5])

    def test_leaves_a_version_that_pypi_has_or_has_passed(self):
        for version in ("2.2.8", "2.2.10"):
            pypi = {version: files(30)}
            self.assertEqual(self.reruns([release("2.2.8")], pypi, True), [], version)

    def test_retries_a_failed_upload(self):
        failed = release("2.2.8", "failure", actor=cadence.UPLOADER)
        self.assertEqual(self.reruns([failed], {"2.2.7": files(9)}), [8])

    def test_half_an_upload_does_not_wait(self):
        for kind in ("bdist_wheel", "sdist"):
            pypi = {"2.2.8": files(0, [kind])}
            failed = release("2.2.8", "failure", actor=cadence.UPLOADER)
            self.assertEqual(self.reruns([failed], pypi), [8], kind)
            # A newer tested version replaces it straight away.
            self.assertEqual(self.reruns([release("2.2.9"), failed], pypi), [9], kind)

    def test_leaves_a_release_that_is_still_running(self):
        for publish in ("running", "success"):
            releases = [release("2.2.9", publish, "in_progress"), release("2.2.8")]
            pypi = {"2.2.7": files(9)}
            self.assertEqual(self.reruns(releases, pypi), [], publish)
            # By hand, it says that nothing was published.
            with self.assertRaisesRegex(SystemExit, "Run this again"):
                self.reruns(releases, pypi, True)

    def test_fails_when_a_published_version_is_not_on_pypi(self):
        published = release("2.2.8", actor=cadence.UPLOADER)
        with self.assertRaisesRegex(SystemExit, "isn't on PyPI"):
            self.reruns([published], {"2.2.7": files(9)})

    def test_fails_when_no_release_has_passed(self):
        with self.assertRaisesRegex(SystemExit, "100 runs"):
            self.reruns([release("2.2.8", "skipped")], {})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        workflows = ROOT / ".github/workflows"
        self.push = (workflows / "push.yaml").read_text()
        self.publish = re.search(
            r"^  Publish:\n(.*?)(?=^  [A-Za-z]|\Z)", self.push, re.MULTILINE | re.DOTALL
        )[1]
        self.latest = (workflows / "publish-latest.yaml").read_text()

    def test_publish_uploads_only_when_publish_latest_reruns_it(self):
        steps = re.split(r"^      - ", self.publish, flags=re.MULTILINE)[1:]
        condition = f"        if: github.triggering_actor %s '{cadence.UPLOADER}'\n"
        self.assertIn(condition % "!=", steps[0])
        for step in steps[1:]:
            self.assertIn(condition % "==", step)
        self.assertIn("gh-action-pypi-publish", steps[-1])
        self.assertIn("skip-existing: true", steps[-1])

    def test_rerunning_publish_reruns_nothing_else(self):
        self.assertIsNone(re.search(r"^    needs:.*\bPublish\b", self.push, re.M))

    def test_publish_latest_runs_only_on_main(self):
        self.assertIn("github.ref == 'refs/heads/main'", self.latest)


if __name__ == "__main__":
    unittest.main()
