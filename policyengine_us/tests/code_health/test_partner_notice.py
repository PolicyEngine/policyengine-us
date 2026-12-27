"""Partner test changes reach Slack once a day per PR, threaded when possible.

.github/partner_notice.py decides each push's message; the Partner API impact
notice workflow runs it. These tests replace Slack with a recorder.
"""

from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github/workflows/partner-api-impact-notice.yaml"
SPEC = importlib.util.spec_from_file_location(
    "partner_notice", REPO / ".github/partner_notice.py"
)
notice = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(notice)

START = datetime(2026, 11, 20, 9, tzinfo=timezone.utc)
BOT = {"SLACK_PARTNER_BOT_TOKEN": "xoxb-test", "SLACK_PARTNER_CHANNEL_ID": "C1"}
WEBHOOK = {"SLACK_PARTNER_WEBHOOK_URL": "https://hooks.slack.test/T/B/X"}
PR = {
    "number": "11200",
    "title": "Raise <!channel> & SNAP",
    "url": "https://github.com/PolicyEngine/policyengine-us/pull/11200",
    "author": "contributor",
    "sha": "a" * 40,
}
A = "policyengine_us/tests/policy/baseline/partners/a.yaml"
B = "policyengine_us/tests/policy/baseline/partners/b.yaml"
NOTICE_PATH = WORKFLOW.relative_to(REPO).as_posix()


class Slack:
    """Records messages; a bot message's timestamp names the push's commit."""

    def __init__(self, sha):
        self.sha = sha
        self.messages = []

    def __call__(self, text, thread_ts, env):
        self.messages.append((text, thread_ts))
        return f"ts-{self.sha[:1]}" if notice.threaded(env) else None


def push(state, files, env, now, sha="a"):
    slack = Slack(sha * 40)
    new_state = notice.notify(state, files, {**PR, "sha": sha * 40}, env, now, slack)
    return new_state, slack.messages


def test_a_bot_threads_every_push_within_a_day_then_starts_a_new_thread():
    state, (first,) = push(None, [A], BOT, START)
    assert first[1] is None and state["ts"] == "ts-a"
    assert "Pushes in the next 24 hours reply in this thread." in first[0]
    state, (reply,) = push(state, [A, B], BOT, START + timedelta(hours=23), "b")
    assert reply[1] == "ts-a"
    assert "Newly changed:" in reply[0] and B in reply[0]
    assert state["started"] == START.isoformat() and state["files"] == [A, B]
    state, (same,) = push(state, [A, B], BOT, START + timedelta(hours=23.5), "c")
    assert same[1] == "ts-a" and "The same partner files" in same[0]
    state, (later,) = push(state, [A, B], BOT, START + timedelta(hours=24), "d")
    assert later[1] is None and state["ts"] == "ts-d"
    assert state["started"] == (START + timedelta(hours=24)).isoformat()


def test_a_webhook_folds_pushes_unless_a_new_partner_file_appears_or_a_day_passes():
    state, (first,) = push(None, [A, B], WEBHOOK, START)
    assert state["ts"] is None
    assert "reply in this thread" not in first[0]
    assert push(state, [A], WEBHOOK, START + timedelta(hours=1)) == (None, [])
    assert push(state, [A, B], WEBHOOK, START + timedelta(hours=23)) == (None, [])
    later, (again,) = push(state, [A, B], WEBHOOK, START + timedelta(hours=24))
    assert later["started"] == (START + timedelta(hours=24)).isoformat()
    folded = {**state, "files": [A]}
    grown, (new,) = push(folded, [A, B], WEBHOOK, START + timedelta(hours=2))
    assert B in new[0] and grown["files"] == [A, B]


def test_a_new_bot_starts_a_thread_after_a_webhook_message():
    state, _ = push(None, [A], WEBHOOK, START)
    state, (first,) = push(state, [A], BOT, START + timedelta(hours=1), "b")
    assert first[1] is None and state["ts"] == "ts-b"


def test_no_credentials_post_nothing():
    assert push(None, [A], {}, START) == (None, [])


def test_titles_cannot_mention_or_link():
    text = notice.new_message(PR, [A], thread=True)
    assert "Raise &lt;!channel&gt; &amp; SNAP" in text
    assert "<!channel>" not in text


def test_long_file_lists_are_cut_at_twenty():
    files = [
        f"policyengine_us/tests/policy/baseline/partners/{i}.yaml" for i in range(25)
    ]
    text = notice.new_message(PR, files, thread=False)
    assert "Changed partner files: 25" in text
    assert text.count("\n- policyengine_us/") == 20
    assert "...and 5 more" in text


def run_notice(tmp_path, monkeypatch, files, **extra_env):
    state = tmp_path / "notice-state" / "state.json"
    messages = []
    monkeypatch.setattr(
        notice, "post", lambda url, payload: messages.append(payload["text"])
    )
    env = {
        **WEBHOOK,
        "PR_NUMBER": PR["number"],
        "PR_TITLE": PR["title"],
        "PR_URL": PR["url"],
        "PR_AUTHOR": PR["author"],
        "HEAD_SHA": PR["sha"],
        **extra_env,
    }
    assert notice.main(["--files", str(files), "--state", str(state)], env) == 0
    return messages, state


@pytest.mark.skipif(
    not shutil.which("bash") or not shutil.which("jq"),
    reason="The workflow file lookup uses bash and jq",
)
@pytest.mark.parametrize(
    "before, after, partner_changes, expected_output",
    [
        ("main", "main", True, "changed=true\nhead=head-sha\n"),
        ("main", "main", False, ""),
        ("main", "main head-moved", True, "changed=true\n"),
        # A stacked PR stays quiet, whatever the event that queued the run said.
        ("parent", "parent", True, ""),
        ("main", "parent", True, ""),
    ],
    ids=["partner", "unrelated", "changed-head", "stacked", "retargeted-away"],
)
def test_workflow_selects_partner_changes_and_renames(
    tmp_path, monkeypatch, before, after, partner_changes, expected_output
):
    workflow = yaml.safe_load(WORKFLOW.read_text())
    (job,) = workflow["jobs"].values()
    lookup = job["steps"][0]
    assert lookup["id"] == "partner-files"

    # Supply two pages of GitHub file rows without making network requests.
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/bin/sh\nset -eu\n"
        'if [ "$2" = "repos/test/repo/pulls/11200" ]; then\n'
        '  if [ -s "$RUNNER_TEMP/partner-files.jsonl" ]; then\n'
        "    set -- $REVISION_AFTER\n"
        "  else\n"
        "    set -- $REVISION_BEFORE\n"
        "  fi\n"
        '  printf "%s\\t%s\\n" "$1" "${2:-head-sha}"\n'
        "  exit 0\n"
        "fi\n"
        '[ "$1 $2 $3 $4" = "api --paginate repos/test/repo/pulls/11200/files?per_page=100 --jq" ]\n'
        'exec jq -r "$5"\n'
    )
    gh.chmod(0o755)
    folder = A.rsplit("/", 1)[0]
    moved_in = f"{folder}/moved in.yaml"
    moved_out = f"{folder}/moved out.yaml"
    renamed = f"{folder}/nested/renamed.yaml"
    removed = f"{folder}/removed.yaml"
    unrelated = [
        {"filename": f"{folder}-examples/test.yaml", "status": "modified"},
        {
            "filename": "docs/after.md",
            "previous_filename": "docs/before.md",
            "status": "renamed",
        },
        {"filename": "docs/copied.yaml", "previous_filename": A, "status": "copied"},
    ]
    changed = [
        {"filename": A, "status": "modified"},
        {"filename": B, "status": "added"},
        {"filename": removed, "status": "removed"},
        {
            "filename": moved_in,
            "previous_filename": "tests/moved in.yaml",
            "status": "renamed",
        },
        {
            "filename": "tests/moved out.yaml",
            "previous_filename": moved_out,
            "status": "renamed",
        },
        {
            "filename": renamed,
            "previous_filename": f"{folder}/old.yaml",
            "status": "renamed",
        },
    ]
    output = tmp_path / "output"
    output.touch()
    subprocess.run(
        ["bash", "-c", lookup["run"]],
        input=json.dumps(unrelated)
        + "\n"
        + json.dumps(changed if partner_changes else []),
        text=True,
        check=True,
        timeout=10,
        env={
            **os.environ,
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_REPOSITORY": "test/repo",
            "PR_NUMBER": PR["number"],
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(output),
            "DEFAULT_BRANCH": "main",
            "REVISION_BEFORE": before,
            "REVISION_AFTER": after,
        },
    )
    files = tmp_path / "partner-files.jsonl"
    assert output.read_text() == expected_output
    if before != "main":
        assert not files.exists()
    elif expected_output:
        messages, state = run_notice(tmp_path, monkeypatch, files)
        expected = sorted([A, B, removed, moved_in, moved_out, renamed])
        assert json.loads(state.read_text())["files"] == expected
        (message,) = messages
        assert [
            line[2:] for line in message.splitlines() if line.startswith("- ")
        ] == expected
    elif not partner_changes:
        messages, state = run_notice(tmp_path, monkeypatch, files)
        assert messages == []
        assert not state.exists()


@pytest.fixture
def git_repo(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("The notice uses Git to compare the PR with main")
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args, check=True):
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            check=check,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def write(files):
        for name, contents in files.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
            git("add", "--", name)

    git("init", "--template=", "-b", "main")
    git("config", "user.name", "Partner Notice Test")
    git("config", "user.email", "notice@example.test")
    return repo, git, write


def write_changes(tmp_path, changes):
    files = tmp_path / "partner-files.jsonl"
    files.write_text("".join(json.dumps(change) + "\n" for change in changes))
    return files


def notified(messages):
    (message,) = messages
    return [line[2:] for line in message.splitlines() if line.startswith("- ")]


def test_a_pr_on_main_drops_a_squash_merged_parents_changes(
    git_repo, tmp_path, monkeypatch, capsys
):
    repo, git, write = git_repo
    folder = A.rsplit("/", 1)[0]
    moved_in = f"{folder}/moved in.yaml"
    moved_out = f"{folder}/moved out.yaml"
    gone = f"{folder}/gone.yaml"
    write(
        {
            A: "one\ntwo\nthree\nfour\nfive\n",
            B: "Common version\n",
            gone: "Removed by the parent\n",
            moved_out: "Moved out by the parent\n",
            "docs/in.yaml": "Moved in by the parent\n",
        }
    )
    git("commit", "-m", "Common history")
    git("switch", "-c", "parent")
    write({A: "Parent's one\ntwo\nthree\nfour\nfive\n"})
    git("rm", gone)
    git("mv", "docs/in.yaml", moved_in)
    git("mv", moved_out, "docs/out.yaml")
    git("commit", "-m", "Parent changes")
    git("switch", "-c", "child")
    git("switch", "main")
    git("merge", "--squash", "parent")
    git("commit", "-m", "Parent PR, squash-merged")
    # Main then changes another line of a test the parent changed.
    write({A: "Parent's one\ntwo\nthree\nfour\nMain's five\n"})
    git("commit", "-m", "Later edit on main")
    git("update-ref", "refs/partner-notice/main", "main")
    git("update-ref", "refs/partner-notice/head", "child")

    inherited = [
        {"partner": A, "paths": [A]},
        {"partner": gone, "paths": [gone]},
        {"partner": moved_in, "paths": [moved_in, "docs/in.yaml"]},
        {"partner": moved_out, "paths": ["docs/out.yaml", moved_out]},
    ]
    env = {"PARTNER_HISTORY": str(repo)}
    files = write_changes(tmp_path, inherited)
    assert run_notice(tmp_path, monkeypatch, files, **env)[0] == []
    assert "The PR changes no partner files." in capsys.readouterr().out

    git("switch", "child")
    write({B: "Child version\n"})
    git("commit", "-m", "Child edit")
    git("update-ref", "refs/partner-notice/head", "child")
    files = write_changes(tmp_path, [*inherited, {"partner": B, "paths": [B]}])
    assert notified(run_notice(tmp_path, monkeypatch, files, **env)[0]) == [B]

    # A PR that conflicts with main waits for the push that resolves it.
    write({A: "Parent's one\ntwo\nthree\nfour\nChild's five\n"})
    git("commit", "-m", "Child edit that conflicts with main")
    git("update-ref", "refs/partner-notice/head", "child")
    capsys.readouterr()
    assert run_notice(tmp_path, monkeypatch, files, **env)[0] == []
    assert "The PR conflicts with main." in capsys.readouterr().out


def test_unavailable_history_keeps_partner_notice(tmp_path, monkeypatch, capsys):
    files = tmp_path / "partner-files.jsonl"
    files.write_text(json.dumps({"partner": A, "paths": [A]}) + "\n")
    messages, _ = run_notice(
        tmp_path, monkeypatch, files, PARTNER_HISTORY=str(tmp_path / "missing")
    )
    (message,) = messages
    assert A in message
    assert "Reporting all listed partner changes" in capsys.readouterr().out


@pytest.mark.skipif(
    not shutil.which("bash") or not shutil.which("jq"),
    reason="The workflow state lookup uses bash and jq",
)
@pytest.mark.parametrize(
    "saved, expected",
    [
        ([], None),
        ([("pull_request_target", NOTICE_PATH)], 0),
        ([("pull_request_target", NOTICE_PATH)] * 2, 1),
        # The PR can change this workflow's triggers or add a workflow.
        ([("pull_request", NOTICE_PATH)], None),
        ([("pull_request", ".github/workflows/pr.yaml")], None),
        ([("pull_request_target", ".github/workflows/other.yaml")], None),
        ([("pull_request_target", NOTICE_PATH), ("pull_request", NOTICE_PATH)], 0),
    ],
    ids=[
        "none",
        "own",
        "newest-own",
        "other-event",
        "other-event-and-workflow",
        "other-workflow",
        "own-below-other",
    ],
)
def test_the_last_notice_comes_from_this_workflow(tmp_path, saved, expected):
    (job,) = yaml.safe_load(WORKFLOW.read_text())["jobs"].values()
    (restore,) = [
        step for step in job["steps"] if step["name"] == "Restore the last notice"
    ]
    # Run i saved the i-th artifact; an expired artifact is newer than all.
    artifacts = [
        {"expired": False, "created_at": f"2026-11-20T0{i}:00:00Z"}
        | {"workflow_run": {"id": i}}
        for i in range(len(saved))
    ] + [
        {"expired": True, "created_at": "2026-11-21T00:00:00Z"}
        | {"workflow_run": {"id": 9}}
    ]
    (tmp_path / "artifacts").write_text(json.dumps({"artifacts": artifacts}))
    for i, (event, path) in enumerate(saved):
        (tmp_path / f"run-{i}").write_text(json.dumps({"event": event, "path": path}))
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/bin/sh\nset -eu\n"
        'cd "$STUB"\n'
        'case "$1 $2" in\n'
        '"api repos/test/repo/actions/artifacts?name=notice-state-pr&per_page=100")\n'
        '  exec jq -r "$4" artifacts ;;\n'
        '"api repos/test/repo/actions/runs/"*)\n'
        '  exec jq -r "$4" "run-${2##*/}" ;;\n'
        '"run download") echo "$3" >> downloaded ;;\n'
        "*) exit 1 ;;\n"
        "esac\n"
    )
    gh.chmod(0o755)
    subprocess.run(
        ["bash", "-c", restore["run"]],
        check=True,
        timeout=10,
        env={
            **os.environ,
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_REPOSITORY": "test/repo",
            "STATE_ARTIFACT": "notice-state-pr",
            "STUB": str(tmp_path),
        },
    )
    downloaded = tmp_path / "downloaded"
    if expected is None:
        assert not downloaded.exists()
    else:
        assert downloaded.read_text() == f"{expected}\n"


def test_the_workflow_runs_trusted_code_once_per_pr_at_a_time():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    # PyYAML reads the bare `on` key as True.
    trigger = workflow[True]["pull_request_target"]
    assert trigger == {"types": ["opened", "reopened", "synchronize", "edited"]}
    assert workflow["concurrency"] == {
        "group": "partner-api-impact-notice-${{ github.event.pull_request.number }}",
        "cancel-in-progress": False,
    }
    assert workflow["permissions"] == {
        "actions": "read",
        "contents": "read",
        "pull-requests": "read",
    }
    (job,) = workflow["jobs"].values()
    # A stacked PR stays quiet; of the edits, only a retarget runs the job.
    assert job["if"] == (
        "github.event.pull_request.base.ref == github.event.repository.default_branch"
        " && (github.event.action != 'edited' ||"
        " github.event.changes.base.ref.from != '')"
    )
    lookup, history, checkout, restore, run, save = job["steps"]
    assert lookup["id"] == "partner-files"
    # The lookup reads the target branch itself: the event's may be stale.
    assert lookup["env"] == {
        "GH_TOKEN": "${{ github.token }}",
        "DEFAULT_BRANCH": "${{ github.event.repository.default_branch }}",
    }
    assert history["if"] == "steps.partner-files.outputs.head != ''"
    assert history["env"] == {
        "HEAD_SHA": "${{ steps.partner-files.outputs.head }}",
        "DEFAULT_BRANCH": "${{ github.event.repository.default_branch }}",
    }
    assert run["env"]["PARTNER_HISTORY"] == "${{ steps.partner-history.outputs.path }}"
    assert checkout["with"] == {"persist-credentials": False}
    assert save["if"] == "steps.notice.outputs.saved == 'true'"
    for step in [checkout, restore, run]:
        assert step["if"] == "steps.partner-files.outputs.changed == 'true'"
    for step in job["steps"]:
        # pull_request_target has secrets: never check out or run PR code, and
        # pass PR text through env, not into a shell command.
        assert "ref" not in step.get("with", {}), step["name"]
        assert "github.event.pull_request" not in step.get("run", ""), step["name"]
    assert run["env"]["PR_TITLE"] == "${{ github.event.pull_request.title }}"
