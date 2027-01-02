"""Give main a version: one commit that bumps it with every pending changelog entry.

push.yaml runs this after each merge, in a checkout of that merge. Jobs can wait
long for a runner, so the first one to get a runner may version main's newest
commit, and with it every merge before it. It does so once main has been quiet
for QUIET seconds. Without that time, a row of merges would make many versions,
each with a full test run. If main never gets quiet, the job makes the version once
LIMIT seconds have passed since the first merge without one. That leaves three
minutes, or several attempts, to finish within half an hour.

Until then, two jobs wait: the newest merge's, and that of the first merge without a
version. Either is enough, so main gets its version even if one of them has no runner
yet, fails or never starts ([skip ci]). The jobs of the merges in between have
nothing to do. If no job is left, the next merge's makes the version, or any of these
jobs when somebody runs it again.

A merge can land while a version is being made. GitHub refuses the push then. The
job waits by the same rule again, and makes the version from main's new newest
commit unless another job does so first. Only the job's own time limit ends this.

Everything about main comes from `git fetch`. Any command that fails, fails the
job: it ends well only if main has the version or another job will make it.
"""

import os
import subprocess
import sys
import time
import tomllib

MESSAGE = "Update PolicyEngine US"  # push.yaml's release jobs look for exactly this.
AUTHOR = "Github Actions[bot]"
QUIET = 3 * 60
LIMIT = 27 * 60
POLL = 15
# A merge that changes these is versioned only by a job that has them.
RECIPE = (".github/workflows/push.yaml", ".github/version_main.py")
CHANGED = ("pyproject.toml", "uv.lock", "CHANGELOG.md", "changelog.d")
CHECK_LIMIT = 10 * 60
GIT_LIMIT = 5 * 60

GUARD_TESTS = [
    *(sys.executable, "-m", "unittest", "discover"),
    *("-s", ".github/tests", "-p", "test_release_*.py", "-v"),
]
LOCK_CHECK = [sys.executable, ".github/release_lock.py", "--committed"]
BUMP = [sys.executable, ".github/bump_version.py"]
LOCK_REFRESH = [sys.executable, ".github/release_lock.py", "--refresh"]


def changelog(version):
    """Build the changelog with isolated registry tooling."""
    return [
        *("uv", "--no-config", "tool", "run", "--isolated"),
        *("--no-env-file", "--no-sources"),
        *("--default-index", "https://pypi.org/simple"),
        *("--python", sys.executable),
        *("towncrier", "build", "--yes", "--version", version),
    ]


def run(command, **extra):
    print("+", *command, flush=True)
    subprocess.run(
        command, check=True, timeout=CHECK_LIMIT, env={**os.environ, **extra}
    )


def git(*arguments):
    return subprocess.run(
        ["git", *arguments],
        check=True,
        timeout=GIT_LIMIT,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout.strip()


def git_says(*question):
    """Git answers some questions with 0 for yes and 1 for no. All else is a failure."""
    command = ["git", *question]
    code = subprocess.run(command, timeout=GIT_LIMIT).returncode
    if code not in (0, 1):
        raise subprocess.CalledProcessError(code, command)
    return code == 0


def contains(newer, older):
    return git_says("merge-base", "--is-ancestor", older, newer)


def same_recipe(one, other):
    return git_says("diff", "--quiet", one, other, "--", *RECIPE)


def fetch_main():
    git("fetch", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main")
    return git("rev-parse", "refs/remotes/origin/main")


def unversioned(tip):
    """The merges since main's last version, newest first, as (commit, time)."""
    merges = []
    log = git("log", "--first-parent", "-z", "--format=%H %ct %B", tip)
    for entry in log.split("\0"):
        commit, seconds, message = entry.split(" ", 2)
        if message.rstrip("\n") == MESSAGE:
            break
        merges.append((commit, int(seconds)))
    return merges


def seconds_left(merges, seen_for):
    """How long until main may get a version.

    `seen_for` is how long this job has seen the newest merge as main's newest. It
    ends the wait even if the clocks here and at GitHub differ.
    """
    now = time.time()
    quiet = max(now - merges[0][1], seen_for)
    return max(0, min(QUIET - quiet, LIMIT - (now - merges[-1][1])))


def notice(text):
    print(f"::notice title=No version from this job::{text}", flush=True)


def wait_for_turn(merge, tried=None):
    """Return the commit to version, or None if another job sees to it.

    `tried` is the first commit that this job tried to version. From then on it stays
    until that commit has a version, also when main has newer merges.
    """
    tip = None
    while True:
        newest = fetch_main()
        if newest != tip:
            tip, since = newest, time.monotonic()
        if not contains(tip, merge):
            raise SystemExit(f"main ({tip}) doesn't contain {merge}.")
        merges = unversioned(tip)
        commits = [commit for commit, _ in merges]
        if not merges or tried and tried not in commits:
            notice(f"Main has a version that includes {tried or merge}.")
            return None
        if not same_recipe(merge, tip):
            notice(f"A merge after {merge} changed how versions are made.")
            return None
        left = seconds_left(merges, time.monotonic() - since)
        if not left:
            return tip
        if not tried and merge not in (commits[0], commits[-1]):
            notice(f"The job of {commits[0]} or {commits[-1]} makes the version.")
            return None
        time.sleep(min(POLL, left))


def commit_version(tip):
    """Make the version commit on top of `tip`, after every check."""
    git("checkout", "--force", "--detach", tip)
    git("clean", "--force", "-d", "-x")
    run(GUARD_TESTS, RELEASE_LOCK_REAL_UV="1")
    run(LOCK_CHECK)
    run(BUMP)
    with open("pyproject.toml", "rb") as file:
        version = tomllib.load(file)["project"]["version"]
    subprocess.run(
        changelog(version),
        check=True,
        timeout=CHECK_LIMIT,
        env={k: v for k, v in os.environ.items() if not k.startswith(("UV_", "PIP_"))},
    )
    run(LOCK_REFRESH)
    git("add", "--", *CHANGED)
    email = f"{os.environ['GITHUB_ACTOR']}@users.noreply.github.com"
    identity = ("-c", f"user.name={AUTHOR}", "-c", f"user.email={email}")
    git(*identity, "commit", "-m", MESSAGE)
    return git("rev-parse", "HEAD")


def push(commit):
    """Push without force, so GitHub accepts it only on top of main's newest commit."""
    command = ["git", "push", "origin", f"{commit}:refs/heads/main"]
    try:
        subprocess.run(command, timeout=GIT_LIMIT)
    except subprocess.TimeoutExpired as error:
        print(error, flush=True)
    # Main itself shows whether it worked, also when the answer got lost.
    return fetch_main()


def main():
    merge = os.environ["GITHUB_SHA"]
    tried = None
    while tip := wait_for_turn(merge, tried):
        tried = tried or tip
        commit = commit_version(tip)
        newest = push(commit)
        if contains(newest, commit):
            print(f"Main has its version: {commit} on {tip}.")
            return
        if newest == tip:
            raise SystemExit(f"The push failed, and main is still at {tip}.")
        print(f"Main moved from {tip} to {newest}. Again from there.", flush=True)


if __name__ == "__main__":
    main()
