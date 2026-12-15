"""Space out PyPI uploads without changing what a release tests.

PyPI limits the project's total storage, and every upload adds about 28 MB.
A release run on main uploads its version only when PyPI's newest version is at
least MINIMUM_HOURS old. The next upload includes every change that the skipped
versions made. Re-running a release uploads it whatever the spacing.

    python .github/release_cadence.py            # decide for this release run
    python .github/release_cadence.py catch-up   # re-run the newest release if due
    python .github/release_cadence.py catch-up --now
"""

from datetime import datetime, timedelta, timezone
import json
import os
import subprocess
import sys
import tomllib
from urllib.request import urlopen


PYPI = "https://pypi.org/pypi/policyengine-us/json"
MINIMUM_HOURS = 6
RELEASE_TITLE = "Update PolicyEngine US"
CADENCE_JOB = "Check PyPI release spacing"


def parse(version):
    return tuple(int(part) for part in version.split("."))


def newest(releases):
    """Return the highest version on PyPI and when its first file arrived.

    The maintenance branch uploads lower versions, which don't count.
    """
    uploaded = {}
    for version, files in releases.items():
        if files and version.replace(".", "").isdigit():
            times = [file["upload_time_iso_8601"] for file in files]
            uploaded[parse(version)] = datetime.fromisoformat(min(times))
    return max(uploaded.items(), default=((), None))


def is_due(releases, now):
    _, uploaded = newest(releases)
    return uploaded is None or now - uploaded >= timedelta(hours=MINIMUM_HOURS)


def read_releases():
    with urlopen(PYPI, timeout=60) as response:
        return json.load(response)["releases"]


def decide(attempt, read=read_releases, now=None):
    """Say whether this release run uploads to PyPI, and why."""
    if attempt > 1:
        return True, "This is a re-run, so it publishes now."
    try:
        releases = read()
    except (OSError, ValueError, KeyError) as error:
        return True, f"PyPI's version list is unavailable ({error}), so publish."
    if is_due(releases, now or datetime.now(timezone.utc)):
        return True, f"PyPI's newest version is at least {MINIMUM_HOURS} hours old."
    return False, (
        f"PyPI's newest version is under {MINIMUM_HOURS} hours old. A later upload "
        "will include this one's changes. To publish now, run the "
        '"Publish latest version" workflow.'
    )


def gh(*arguments):
    return subprocess.run(
        ["gh", "api", *arguments], check=True, capture_output=True, text=True
    ).stdout


def newest_tested_release(repository):
    """Return the newest release run whose tests passed, with its spacing job.

    The spacing job runs only after every test passes. Its result says more than
    the run's: a run also fails when only the upload does. Return no job while a
    re-run is in progress, because that run is about to publish.
    """
    runs = json.loads(
        gh(
            f"repos/{repository}/actions/workflows/push.yaml/runs"
            "?branch=main&per_page=100"
        )
    )["workflow_runs"]
    for run in runs:
        if run["display_title"] != RELEASE_TITLE:
            continue
        if run["status"] != "completed":
            if run["run_attempt"] > 1:
                return run, None
            continue
        jobs = json.loads(
            gh(f"repos/{repository}/actions/runs/{run['id']}/jobs?per_page=100")
        )["jobs"]
        for job in jobs:
            if job["name"] == CADENCE_JOB and job["conclusion"] == "success":
                return run, job
    return None, None


def catch_up(repository, immediately):
    run, job = newest_tested_release(repository)
    if run is None:
        return "No tested release found."
    if job is None:
        return f"A re-run is already in progress: {run['html_url']}"
    project = gh(
        "-H",
        "Accept: application/vnd.github.raw+json",
        f"repos/{repository}/contents/pyproject.toml?ref={run['head_sha']}",
    )
    version = tomllib.loads(project)["project"]["version"]
    releases = read_releases()
    published, _ = newest(releases)
    if parse(version) <= published:
        return f"PyPI already has {version} or a newer version."
    if not immediately and not is_due(releases, datetime.now(timezone.utc)):
        return f"{version} is ready but not due yet."
    # This also re-runs the jobs that need it, which is only Publish.
    gh("--method", "POST", f"repos/{repository}/actions/jobs/{job['id']}/rerun")
    return f"Publishing {version}: {run['html_url']}"


def main(arguments):
    if arguments[:1] == ["catch-up"]:
        print(catch_up(os.environ["GITHUB_REPOSITORY"], "--now" in arguments))
        return
    publish, reason = decide(int(os.environ["GITHUB_RUN_ATTEMPT"]))
    print(f"::notice::{reason}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"publish={str(publish).lower()}", file=output)


if __name__ == "__main__":
    main(sys.argv[1:])
