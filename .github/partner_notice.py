"""Tell Slack when a PR changes partner API contract tests, one thread a day.

The Partner API impact notice workflow runs this on each push to a PR that
changes policyengine_us/tests/policy/baseline/partners/**. Each run reads the
state the PR's previous run saved and returns the state for the next run.
For stacked PRs, Git history helps distinguish upstream merges from PR edits.
For PRs based on main, a listed file that matches main is not a PR edit.

- With SLACK_PARTNER_BOT_TOKEN and SLACK_PARTNER_CHANNEL_ID, the first push
  starts a thread and every push in the next 24 hours replies in it; a later
  push starts a new thread.
- With only SLACK_PARTNER_WEBHOOK_URL, which cannot reply in a thread, a push
  posts only when the last message is 24 hours old or the PR now changes a
  partner file that message did not list.

This helper uses only the standard library.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request


WINDOW = timedelta(hours=24)
MAX_LISTED = 20
POST_MESSAGE = "https://slack.com/api/chat.postMessage"
PARTNERS = "policyengine_us/tests/policy/baseline/partners/"


def git(history: str, *args: str) -> bytes:
    return subprocess.run(
        ["git", "--literal-pathspecs", "-C", history, *args],
        check=True,
        stdout=subprocess.PIPE,
        timeout=30,
    ).stdout


def without_main_imports(changes: list[dict], history: str) -> list[dict]:
    """Filter paths changed only by an automatic merge from main's history."""
    paths = sorted({path for change in changes for path in change["paths"]})
    commits = git(
        history,
        "rev-list",
        "--first-parent",
        "--parents",
        "refs/partner-notice/base..refs/partner-notice/head",
    ).decode("ascii")
    mainline = set(
        git(history, "rev-list", "--first-parent", "refs/partner-notice/main")
        .decode("ascii")
        .splitlines()
    )
    inherited = set()
    edited = set()

    def diff_paths(*args: str) -> set[str]:
        output = git(history, *args, "--no-renames", "--name-only", "-z", "--", *paths)
        return {os.fsdecode(path) for path in output.split(b"\0") if path}

    for line in commits.splitlines():
        commit, parent, *merged = line.split()
        touched = diff_paths("diff", parent, commit)
        if commit in mainline:
            # A branch rebuilt on a newer main carries main's own commits.
            inherited.update(touched)
        elif len(merged) == 1 and merged[0] in mainline and touched:
            inherited.update(touched)
            # Replay the merge so automatic combinations of both sides are
            # omitted while edits made during conflict resolution are kept.
            edited.update(
                diff_paths("show", "--format=", "--diff-merges=remerge", commit)
            )
        else:
            edited.update(touched)

    return [
        change
        for change in changes
        if not (
            inherited.issuperset(change["paths"]) and edited.isdisjoint(change["paths"])
        )
    ]


def without_main_copies(changes: list[dict], tree: dict) -> list[dict]:
    """Filter changes that leave every path as the default branch has it.

    A PR that moves onto main after its parent PR is squash-merged lists the
    parent's partner changes until it merges main. `tree` is GitHub's recursive
    tree of the partner folder on the default branch.
    """
    if tree.get("truncated"):
        raise ValueError("The partner folder's tree is truncated")
    main = {
        PARTNERS + entry["path"]: entry["sha"]
        for entry in tree["tree"]
        if entry["type"] == "blob"
    }

    def matches_main(change: dict) -> bool:
        # The head has a blob at the first path only; a rename's source is gone.
        heads = [change["head"], *[None] * (len(change["paths"]) - 1)]
        return all(
            path.startswith(PARTNERS) and main.get(path) == head
            for path, head in zip(change["paths"], heads)
        )

    return [change for change in changes if not matches_main(change)]


def escape(text: str) -> str:
    """Slack reads &, < and > as entities, links and mentions."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def threaded(env: dict) -> bool:
    return bool(
        env.get("SLACK_PARTNER_BOT_TOKEN") and env.get("SLACK_PARTNER_CHANNEL_ID")
    )


def decide(state: dict | None, files: list[str], now: datetime, thread: bool) -> str:
    """new: start a message; reply: answer in its thread; skip: stay quiet."""
    if not state or now - datetime.fromisoformat(state["started"]) >= WINDOW:
        return "new"
    if thread:
        # A webhook message has no thread to reply in.
        return "reply" if state.get("ts") else "new"
    return "new" if set(files) - set(state["files"]) else "skip"


def listed(files: list[str]) -> list[str]:
    lines = [f"- {escape(file)}" for file in files[:MAX_LISTED]]
    if len(files) > MAX_LISTED:
        lines.append(f"- ...and {len(files) - MAX_LISTED} more in the PR's file diff.")
    return lines


def new_message(pr: dict, files: list[str], thread: bool) -> str:
    lines = [
        ":warning: Partner API contract tests changed",
        f"PR: <{pr['url']}|#{pr['number']} {escape(pr['title'])}>",
        f"Author: {escape(pr['author'])}",
        f"Changed partner files: {len(files)}",
        *listed(files),
        "",
        "Please review whether this changes partner-facing API behavior before merge.",
    ]
    if thread:
        lines.append("Pushes in the next 24 hours reply in this thread.")
    return "\n".join(lines)


def reply_message(pr: dict, files: list[str], previous: list[str]) -> str:
    added = sorted(set(files) - set(previous))
    removed = sorted(set(previous) - set(files))
    lines = [
        f"New commit <{pr['url']}/commits/{pr['sha']}|{pr['sha'][:7]}>: "
        f"{len(files)} partner files changed."
    ]
    if added:
        lines += ["Newly changed:", *listed(added)]
    if removed:
        lines += ["No longer changed:", *listed(removed)]
    if not added and not removed:
        lines.append("The same partner files as the last message.")
    return "\n".join(lines)


def post(url: str, payload: dict, token: str | None = None) -> str:
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers=headers
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode()


def send(text: str, thread_ts: str | None, env: dict) -> str | None:
    """Post a message and return its thread timestamp (None from a webhook)."""
    if not threaded(env):
        post(env["SLACK_PARTNER_WEBHOOK_URL"], {"text": text})
        return None
    payload = {
        "channel": env["SLACK_PARTNER_CHANNEL_ID"],
        "text": text,
        "unfurl_links": False,
    }
    if thread_ts:
        payload["thread_ts"] = thread_ts
    reply = json.loads(post(POST_MESSAGE, payload, env["SLACK_PARTNER_BOT_TOKEN"]))
    if not reply.get("ok"):
        raise RuntimeError(f"Slack rejected the message: {reply.get('error')}")
    return reply["ts"]


def notify(state, files, pr, env, now, send=send):
    """Post what this push needs and return the state to save, or None."""
    thread = threaded(env)
    if not thread and not env.get("SLACK_PARTNER_WEBHOOK_URL"):
        print("::notice::No Slack credentials are configured; skipping the notice.")
        return None
    action = decide(state, files, now, thread)
    if action == "skip":
        print("Folded into the last message: no new partner files within 24 hours.")
        return None
    if action == "reply":
        send(reply_message(pr, files, state["files"]), state["ts"], env)
        return {**state, "files": files, "sha": pr["sha"]}
    ts = send(new_message(pr, files, thread), None, env)
    return {"started": now.isoformat(), "ts": ts, "files": files, "sha": pr["sha"]}


def main(argv: list[str] | None = None, env: dict | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--files",
        required=True,
        help="the PR's partner file changes as JSON lines",
    )
    parser.add_argument("--state", required=True, help="state file to read and write")
    args = parser.parse_args(argv)
    env = dict(os.environ) if env is None else env
    with Path(args.files).open(encoding="utf-8") as paths:
        changes = [json.loads(line) for line in paths]
    if changes and (history := env.get("PARTNER_HISTORY")):
        try:
            changes = without_main_imports(changes, history)
        except (OSError, subprocess.SubprocessError, ValueError):
            print(
                "::warning::Could not inspect PR history. Reporting all listed partner changes."
            )
    if changes and (tree := env.get("PARTNER_MAIN_TREE")):
        try:
            changes = without_main_copies(changes, json.loads(Path(tree).read_text()))
        except (OSError, ValueError, KeyError, TypeError):
            print(
                "::warning::Could not compare with the default branch. Reporting all listed partner changes."
            )
    files = sorted({change["partner"] for change in changes})
    if not files:
        print("The PR changes no partner files.")
        return 0
    state_path = Path(args.state)
    state = json.loads(state_path.read_text()) if state_path.exists() else None
    pr = {
        "number": env["PR_NUMBER"],
        "title": env["PR_TITLE"],
        "url": env["PR_URL"],
        "author": env["PR_AUTHOR"],
        "sha": env["HEAD_SHA"],
    }
    new_state = notify(state, files, pr, env, datetime.now(timezone.utc))
    if new_state is not None:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(new_state, indent=2) + "\n")
    if env.get("GITHUB_OUTPUT"):
        with open(env["GITHUB_OUTPUT"], "a") as output:
            output.write(f"saved={'true' if new_state is not None else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
