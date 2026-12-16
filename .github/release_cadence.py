"""Upload main's newest tested version to PyPI about every six hours.

PyPI limits the project's total storage, and every version adds about 28 MB. So
a release runs its tests, but its Publish job in push.yaml leaves the upload to
this script. publish-latest.yaml runs it every two hours. When an upload is due,
it re-runs the newest tested release's Publish job, which uploads, and waits for
the result. PyPI accepts uploads only from push.yaml, so this script can't upload
by itself. Each upload includes every change that the skipped versions made.

    python .github/release_cadence.py         # upload if it's due
    python .github/release_cadence.py --now   # upload without waiting
"""

from datetime import datetime, timedelta, timezone
import json
import os
import subprocess
import sys
import time
import tomllib
from urllib.request import urlopen


PYPI = "https://pypi.org/pypi/policyengine-us/json"
# The third two-hourly run after an upload starts just under six hours later.
SPACING = timedelta(hours=5)
RELEASE_TITLE = "Update PolicyEngine US"
# Publish uploads only when this account, the workflow's own token, re-runs it.
UPLOADER = "github-actions[bot]"


def parse(version):
    return tuple(int(part) for part in version.split("."))


def read_releases():
    with urlopen(PYPI, timeout=60) as response:
        return json.load(response)["releases"]


def newest(releases):
    """Return the highest version on PyPI and its files.

    The maintenance branch uploads lower versions, which don't count.
    """
    uploaded = {
        parse(version): files
        for version, files in releases.items()
        if files and version.replace(".", "").isdigit()
    }
    return max(uploaded.items(), default=((), []))


def age(files, now):
    return now - min(datetime.fromisoformat(f["upload_time_iso_8601"]) for f in files)


def gh(*arguments):
    return subprocess.run(
        ["gh", "api", *arguments], check=True, stdout=subprocess.PIPE, text=True
    ).stdout


def publish_job(repository, run_id):
    """Return the Publish job from the run's latest attempt, or None."""
    path = f"repos/{repository}/actions/runs/{run_id}/jobs?per_page=100"
    for page in json.loads(gh("--paginate", "--slurp", path)):
        for job in page["jobs"]:
            if job["name"] == "Publish":
                return job


def newest_tested_release(repository):
    """Return main's newest release run that reached Publish, and that job.

    Publish starts only after every test it needs passes. A release that is still
    testing has no Publish job yet. GitHub marks the job as skipped when a test
    fails or is cancelled.
    """
    path = f"repos/{repository}/actions/workflows/push.yaml/runs"
    runs = json.loads(gh(f"{path}?branch=main&per_page=100"))["workflow_runs"]
    for run in runs:
        if run["display_title"] != RELEASE_TITLE:
            continue
        job = publish_job(repository, run["id"])
        if job and job["conclusion"] != "skipped":
            return run, job
    sys.exit("None of main's last 100 runs is a tested release.")


def version_at(repository, commit):
    pyproject = gh(
        "-H",
        "Accept: application/vnd.github.raw+json",
        f"repos/{repository}/contents/pyproject.toml?ref={commit}",
    )
    return tomllib.loads(pyproject)["project"]["version"]


def publish_latest(repository, immediately):
    run, job = newest_tested_release(repository)
    version = version_at(repository, run["head_sha"])
    published, files = newest(read_releases())
    complete = {"bdist_wheel", "sdist"} <= {file["packagetype"] for file in files}
    if parse(version) < published or (parse(version) == published and complete):
        return f"PyPI already has {version} or a newer version."
    # PyPI's list can lag an upload by a few minutes.
    if run["triggering_actor"]["login"] == UPLOADER and job["conclusion"] == "success":
        return f"{version} was already uploaded: {run['html_url']}"
    # A version that lacks one of its files doesn't hold up the next upload.
    if complete and not immediately:
        if age(files, datetime.now(timezone.utc)) < SPACING:
            return f"{version} is tested but not due yet."
    if run["status"] != "completed":
        message = f"{version} is still running: {run['html_url']}"
        if immediately:
            sys.exit(f"{message}\nRun this again when it finishes.")
        return message
    print(f"Publishing {version}: {run['html_url']}", flush=True)
    gh("--method", "POST", f"repos/{repository}/actions/jobs/{job['id']}/rerun")
    # The re-run gets a new job. Wait for it, so that a failed upload fails here
    # too and the next check can't start another upload alongside this one.
    upload = job
    while upload["id"] == job["id"] or upload["conclusion"] is None:
        time.sleep(30)
        upload = publish_job(repository, run["id"]) or job
    if upload["conclusion"] != "success":
        sys.exit(f"Publishing {version} ended with: {upload['conclusion']}")
    return f"Published {version}."


if __name__ == "__main__":
    print(publish_latest(os.environ["GITHUB_REPOSITORY"], "--now" in sys.argv[1:]))
