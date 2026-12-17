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
# push.yaml's Publish job uploads only when this account re-runs it.
UPLOADER = "github-actions[bot]"


def files(hours_ago, kinds=("bdist_wheel", "sdist")):
    time = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return [{"upload_time_iso_8601": time, "packagetype": kind} for kind in kinds]


def publish_job(attempt, conclusion, upload="skipped"):
    """A Publish job, and how its upload step ended."""
    return {
        "id": 500 + attempt,
        "name": "Publish",
        "run_attempt": attempt,
        "conclusion": conclusion,
        "steps": [
            {"name": "Checkout repo", "conclusion": "success"},
            {"name": cadence.UPLOAD_STEP, "conclusion": upload},
        ],
    }


def release(version, publish="success", status="completed", upload="skipped"):
    """A release run, with its Publish job's conclusion, or None for no such job."""
    run_id = 100 + cadence.parse(version)[-1]
    run = {
        "id": run_id,
        "run_attempt": 1,
        "display_title": cadence.RELEASE_TITLE,
        "created_at": (NOW - timedelta(hours=1)).isoformat(),
        "status": status,
        "head_sha": version,  # The stub reads the version back from the commit.
        "html_url": f"run {run_id}",
    }
    if publish is None:
        return run, None
    return run, publish_job(1, None if publish == "running" else publish, upload)


class PublishLatestTests(unittest.TestCase):
    def reruns(
        self, releases, pypi, immediately=False, upload="success", version="", stop=None
    ):
        """Return the patch numbers of the releases whose Publish job is re-run.

        A re-run adds an attempt. The stub lists no job for it at first, then one
        without a conclusion, then one whose upload step ended as ``upload``. By
        then someone has re-run the job again, and that third attempt passed without
        uploading.
        """
        requested = []
        waits = []
        self.pages = []

        def gh(*arguments):
            path = arguments[-1]
            if path.endswith("/rerun"):
                self.assertEqual(arguments[:2], ("--method", "POST"))
                self.assertIn("/actions/jobs/", path)
                job_id = int(path.split("/")[-2])
                requested.append(job_id - 600)
                return ""
            if "/workflows/push.yaml/runs?branch=main" in path:
                page = int(re.search(r"&per_page=100&page=(\d+)$", path)[1])
                self.pages.append(page)
                listed = releases[100 * (page - 1) : 100 * page]
                return json.dumps({"workflow_runs": [run for run, _ in listed]})
            if "/jobs?" in path:
                self.assertEqual(arguments[:2], ("--paginate", "--slurp"))
                run_id = int(re.search(r"runs/(\d+)/jobs", path)[1])
                publish = next(job for run, job in releases if run["id"] == run_id)
                lint = {"name": "Lint", "run_attempt": 1, "conclusion": "success"}
                jobs = [publish | {"id": 500 + run_id}] if publish else []
                if run_id - 100 in requested and len(waits) > 1:
                    jobs.append(publish_job(2, None, None))
                if run_id - 100 in requested and len(waits) > 2:
                    jobs = [publish_job(3, "success"), *jobs[:1]]
                    passed = "success" if upload == "skipped" else upload
                    jobs.append(publish_job(2, passed, upload))
                return json.dumps([{"jobs": [lint]}, {"jobs": jobs}])
            return f'[project]\nversion = "{path.rpartition("=")[2]}"\n'

        with (
            patch.dict(cadence.os.environ, {"VERSION": version}),
            patch.object(cadence, "gh", gh),
            patch.object(cadence, "read_releases", lambda: pypi),
            patch.object(cadence, "datetime", wraps=datetime) as clock,
            patch.object(cadence.time, "sleep", waits.append),
            patch("builtins.print"),
        ):
            clock.now.return_value = NOW
            if stop:
                with self.assertRaisesRegex(SystemExit, stop):
                    cadence.publish_latest("owner/repo", immediately)
                self.assertEqual(requested, [])
            else:
                cadence.publish_latest("owner/repo", immediately)
        # It returns only once the upload has a conclusion.
        self.assertEqual(len(waits), 3 if requested else 0)
        return requested

    def test_waits_until_an_upload_is_due(self):
        for hours, due in ((0, []), (22.99, []), (23, [8]), (30, [8])):
            pypi = {"2.2.7": files(hours)}
            self.assertEqual(self.reruns([release("2.2.8")], pypi), due, hours)

    def test_by_hand_it_does_not_wait(self):
        pypi = {"2.2.7": files(0)}
        self.assertEqual(self.reruns([release("2.2.8")], pypi, True), [8])

    def test_empty_version_takes_the_newest_tested_release_now(self):
        releases = [release("2.240.4", "skipped"), release("2.240.3")]
        pypi = {"2.240.2": files(0)}
        self.assertEqual(self.reruns(releases, pypi, True, version=""), [3])

    def test_publishes_the_chosen_version_when_main_and_pypi_are_higher(self):
        releases = [release("2.240.30"), release("2.240.3"), release("2.240.2")]
        pypi = {"2.240.10": files(0)}
        self.assertEqual(self.reruns(releases, pypi, True, version="2.240.3"), [3])

    def test_chosen_version_must_match_a_release(self):
        merge, job = release("2.240.3")
        merge["display_title"] = "Fix a credit (#1)"
        releases = [(merge, job), release("2.240.4")]
        self.reruns(
            releases, {}, True, version="2.240.3", stop="2.240.3.*last 1,000 runs"
        )

    def test_looks_back_past_the_first_100_runs_for_the_chosen_version(self):
        run, job = release("2.240.9")
        merges = [(run | {"display_title": "Fix a credit (#1)"}, job)] * 99
        releases = [release("2.240.4"), *merges, release("2.240.3")]
        self.assertEqual(self.reruns(releases, {}, True, version="2.240.3"), [3])
        self.assertEqual(self.pages, [1, 2])

    def test_stops_looking_at_a_lower_version(self):
        run, job = release("2.240.9")
        merges = [(run | {"display_title": "Fix a credit (#1)"}, job)] * 98
        releases = [release("2.240.10"), release("2.240.8"), *merges]
        self.reruns(
            [*releases, release("2.240.9")],
            {},
            True,
            version="2.240.9",
            stop="No release of 2.240.9",
        )
        self.assertEqual(self.pages, [1])

    def test_chosen_release_must_have_reached_publish(self):
        for publish in ("skipped", None):
            releases = [release("2.240.3", publish), release("2.240.2")]
            self.reruns(
                releases,
                {},
                True,
                version="2.240.3",
                stop="2.240.3.*tests failed or were cancelled",
            )

    def test_chosen_release_must_have_finished(self):
        for publish in (None, "running", "success"):
            releases = [release("2.240.3", publish, "in_progress"), release("2.240.2")]
            self.reruns(
                releases, {}, True, version="2.240.3", stop="2.240.3 is still running"
            )

    def test_leaves_the_chosen_version_if_pypi_has_both_files(self):
        pypi = {"2.240.3": files(40), "2.240.4": files(1)}
        self.assertEqual(
            self.reruns([release("2.240.3")], pypi, True, version="2.240.3"), []
        )

    def test_retries_the_chosen_version_if_pypi_has_only_one_file(self):
        failed = release("2.240.3", "failure", upload="failure")
        for kind in ("bdist_wheel", "sdist"):
            pypi = {"2.240.3": files(1, [kind]), "2.240.4": files(0)}
            self.assertEqual(
                self.reruns([failed], pypi, True, version="2.240.3"), [3], kind
            )

    def test_does_not_repeat_a_successful_chosen_upload(self):
        uploaded = release("2.240.3", upload="success")
        self.assertEqual(self.reruns([uploaded], {}, True, version="2.240.3"), [])

    def test_fails_if_the_chosen_attempt_did_not_upload(self):
        with self.assertRaisesRegex(SystemExit, "2.240.3 was not .*/attempts/2"):
            self.reruns(
                [release("2.240.3")], {}, True, upload="skipped", version="2.240.3"
            )

    def test_rejects_invalid_versions(self):
        for version in ("2.240.3rc1", "--now", " ", ".3", "2..3", "2.3.", "2.3\n"):
            self.reruns([], {}, True, version=version, stop="Invalid version")

    def test_chosen_release_expires_30_days_after_the_initial_run(self):
        run, job = release("2.240.3")
        run["created_at"] = (NOW - timedelta(days=30, seconds=1)).isoformat()
        run["updated_at"] = NOW.isoformat()
        self.reruns(
            [(run, job)],
            {},
            True,
            version="2.240.3",
            stop=r"30 days.*initial run.*\nhttps://docs.github.com/.*re-run-workflows-and-jobs",
        )
        run["created_at"] = (
            NOW - timedelta(days=30) + timedelta(seconds=1)
        ).isoformat()
        self.assertEqual(self.reruns([(run, job)], {}, True, version="2.240.3"), [3])

    def test_only_a_new_highest_version_resets_the_schedule(self):
        releases = [release("2.240.5"), release("2.240.3")]
        pypi = {"2.240.2": files(25)}
        self.assertEqual(self.reruns(releases, pypi, True, version="2.240.3"), [3])
        pypi["2.240.3"] = files(0)
        self.assertEqual(self.reruns(releases, pypi), [])
        # The same upload below PyPI's highest version leaves the check due.
        pypi["2.240.4"] = files(25)
        self.assertEqual(self.reruns(releases, pypi, version="2.240.3"), [5])

    def test_first_file_sets_the_clock(self):
        upload = files(23, ["bdist_wheel"]) + files(1, ["sdist"])
        self.assertEqual(self.reruns([release("2.2.8")], {"2.2.7": upload}), [8])

    def test_highest_version_sets_the_clock(self):
        # 2.10.0 is higher than 2.9.0. A later maintenance upload, a version
        # without files and a pre-release don't count.
        pypi = {
            "2.9.0": files(1),
            "2.10.0": files(25),
            "2.2.4": files(1),
            "2.11.0": [],
            "2.12.0rc1": files(1),
        }
        self.assertEqual(cadence.newest(pypi), ((2, 10, 0), files(25)))
        self.assertEqual(self.reruns([release("2.13.5")], pypi), [5])
        self.assertEqual(self.reruns([release("2.9.5")], pypi, True), [])

    def test_takes_the_newest_tested_release(self):
        merge, _ = release("2.3.9")
        merge["display_title"] = "Fix a credit (#1)"
        releases = [
            (merge, "success"),
            release("2.3.8", None, "in_progress"),
            release("2.3.7", "skipped"),  # It failed a test.
            release("2.3.5"),
            release("2.3.4"),
        ]
        self.assertEqual(self.reruns(releases, {"2.3.3": files(30)}), [5])

    def test_leaves_a_version_that_pypi_has_or_has_passed(self):
        for version in ("2.2.8", "2.2.10"):
            pypi = {version: files(30)}
            self.assertEqual(self.reruns([release("2.2.8")], pypi, True), [], version)

    def test_fails_when_nothing_is_uploaded(self):
        # A job that skips its upload step passes.
        for conclusion in ("failure", "cancelled", "timed_out", "skipped"):
            with self.assertRaisesRegex(SystemExit, "2.2.8 was not .*/attempts/2"):
                self.reruns([release("2.2.8")], {"2.2.7": files(30)}, upload=conclusion)

    def test_retries_an_upload_that_failed_or_was_cancelled(self):
        for conclusion in ("failure", "cancelled", "timed_out"):
            last = release("2.2.8", conclusion, upload=conclusion)
            releases = [last, release("2.2.7")]
            self.assertEqual(self.reruns(releases, {"2.2.7": files(30)}), [8])
            # A scheduled check waits until an upload is due. By hand, it doesn't.
            self.assertEqual(self.reruns(releases, {"2.2.7": files(1)}), [])
            self.assertEqual(self.reruns(releases, {"2.2.7": files(1)}, True), [8])

    def test_half_an_upload_does_not_wait(self):
        for kind in ("bdist_wheel", "sdist"):
            pypi = {"2.2.8": files(0, [kind])}
            failed = release("2.2.8", "failure", upload="failure")
            self.assertEqual(self.reruns([failed], pypi), [8], kind)
            # A newer tested version replaces it straight away.
            self.assertEqual(self.reruns([release("2.2.9"), failed], pypi), [9], kind)

    def test_leaves_a_release_that_is_still_running(self):
        for publish in ("running", "success"):
            releases = [release("2.2.9", publish, "in_progress"), release("2.2.8")]
            pypi = {"2.2.7": files(30)}
            self.assertEqual(self.reruns(releases, pypi), [], publish)
            # By hand, it says that nothing was published.
            with self.assertRaisesRegex(SystemExit, "Run this again"):
                self.reruns(releases, pypi, True)

    def test_does_not_repeat_an_upload_that_pypi_does_not_list_yet(self):
        uploaded = release("2.2.8", upload="success")
        for by_hand in (False, True):
            self.assertEqual(self.reruns([uploaded], {"2.2.7": files(30)}, by_hand), [])

    def test_fails_when_no_release_has_passed(self):
        with self.assertRaisesRegex(SystemExit, "1,000 runs"):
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
        condition = f"        if: github.triggering_actor %s '{UPLOADER}'\n"
        self.assertIn(condition % "!=", steps[0])
        for step in steps[1:]:
            self.assertIn(condition % "==", step)
        self.assertTrue(steps[-1].startswith(f"name: {cadence.UPLOAD_STEP}\n"))
        self.assertIn("gh-action-pypi-publish", steps[-1])
        self.assertIn("skip-existing: true", steps[-1])

    def test_rerunning_publish_reruns_nothing_else(self):
        self.assertIsNone(re.search(r"^    needs:.*\bPublish\b", self.push, re.M))

    def test_publish_latest_runs_only_on_main(self):
        self.assertIn("github.ref == 'refs/heads/main'", self.latest)

    def test_publish_latest_passes_the_optional_version_through_env(self):
        self.assertIn("workflow_dispatch:\n    inputs:\n      version:", self.latest)
        self.assertIn("type: string\n        required: false", self.latest)
        self.assertIn("VERSION: ${{ inputs.version || '' }}", self.latest)
        self.assertIn(
            "github.event_name == 'workflow_dispatch' && '--now' || '--if-due'",
            self.latest,
        )
        self.assertIn('run: python .github/release_cadence.py "$WHEN"\n', self.latest)
        self.assertNotRegex(self.latest, r"run:.*\$\{\{")

    def test_publish_latest_runs_one_at_a_time(self):
        # A check that outlives its time limit would leave an upload unwatched.
        self.assertIn("\nconcurrency: publish-latest\n", self.latest)
        limits = [
            int(re.search(r"^    timeout-minutes: (\d+)", text, re.M)[1])
            for text in (self.publish, self.latest)
        ]
        self.assertLess(*limits)


if __name__ == "__main__":
    unittest.main()
