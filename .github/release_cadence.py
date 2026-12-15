"""Space out PyPI uploads without changing what a release tests.

PyPI limits the project's total storage, and every version adds about 28 MB.
After the tests pass, push.yaml's Publish job uploads its version only when
PyPI's newest version is at least MINIMUM_HOURS old. The next upload includes
every change that the skipped versions made.

    python .github/release_cadence.py            # decide in the Publish job
    python .github/release_cadence.py catch-up   # re-run a skipped Publish job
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
# Who re-runs a Publish job when publish-latest.yaml asks for it.
CATCH_UP_ACTOR = "github-actions[bot]"


def parse(version):
    return tuple(int(part) for part in version.split("."))


def version_in(pyproject):
    return parse(tomllib.loads(pyproject)["project"]["version"])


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


def is_due(files, now):
    times = [datetime.fromisoformat(file["upload_time_iso_8601"]) for file in files]
    return not times or now - min(times) >= timedelta(hours=MINIMUM_HOURS)


def decide(version, catching_up, read=read_releases, now=None):
    """Say whether the Publish job uploads ``version``, and why."""
    try:
        published, files = newest(read())
        due = is_due(files, now or datetime.now(timezone.utc))
    except Exception as error:
        return True, f"PyPI's version list is unreadable ({error!r}), so publish."
    if version < published:
        return False, "PyPI already has a newer version, which includes this one."
    if version == published:
        return True, "PyPI has this version. Upload any file that is missing."
    if catching_up:
        return True, '"Publish latest version" asked for this upload.'
    if due:
        return True, f"PyPI's newest version is at least {MINIMUM_HOURS} hours old."
    return False, (
        f"PyPI's newest version is under {MINIMUM_HOURS} hours old. A later upload "
        "will include this one's changes. To publish now, run the "
        '"Publish latest version" workflow.'
    )


def gh(*arguments):
    return subprocess.run(
        ["gh", "api", *arguments], check=True, stdout=subprocess.PIPE, text=True
    ).stdout


def newest_tested_release(repository):
    """Return main's newest release run that reached Publish, and that job.

    Publish starts only after every test it needs passes, so a release that is
    still testing has no Publish job, and one that failed a test skipped it.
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
        jobs = json.loads(
            gh(f"repos/{repository}/actions/runs/{run['id']}/jobs?per_page=100")
        )["jobs"]
        for job in jobs:
            if job["name"] == "Publish" and (
                job["conclusion"] not in ("skipped", "cancelled")
            ):
                return run, job
    sys.exit("None of main's last 100 runs is a tested release.")


def catch_up(repository, immediately):
    run, job = newest_tested_release(repository)
    if run["status"] != "completed":
        return f"The newest tested release is still running: {run['html_url']}"
    version = version_in(
        gh(
            "-H",
            "Accept: application/vnd.github.raw+json",
            f"repos/{repository}/contents/pyproject.toml?ref={run['head_sha']}",
        )
    )
    name = ".".join(map(str, version))
    published, files = newest(read_releases())
    complete = {"bdist_wheel", "sdist"} <= {file["packagetype"] for file in files}
    if version < published or (version == published and complete):
        return f"PyPI already has {name} or a newer version."
    now = datetime.now(timezone.utc)
    if version > published and not immediately and not is_due(files, now):
        return f"{name} is ready but not due yet."
    gh("--method", "POST", f"repos/{repository}/actions/jobs/{job['id']}/rerun")
    return f"Publishing {name}: {run['html_url']}"


def main(arguments):
    if arguments[:1] == ["catch-up"]:
        print(catch_up(os.environ["GITHUB_REPOSITORY"], "--now" in arguments))
        return
    with open("pyproject.toml") as file:
        version = version_in(file.read())
    catching_up = os.environ["GITHUB_TRIGGERING_ACTOR"] == CATCH_UP_ACTOR
    publish, reason = decide(version, catching_up)
    print(f"::notice::{reason}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"publish={str(publish).lower()}", file=output)


if __name__ == "__main__":
    main(sys.argv[1:])
