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
    "base_ref, partner_changes, head_changed, expected_output",
    [
        ("main", True, False, "changed=true\n"),
        ("main", False, False, ""),
        ("parent", True, False, "changed=true\nbase=base-sha\nhead=head-sha\n"),
        ("parent", True, True, "changed=true\n"),
    ],
    ids=["partner", "unrelated", "stable-stack", "changed-head"],
)
def test_workflow_selects_partner_changes_and_renames(
    tmp_path, monkeypatch, base_ref, partner_changes, head_changed, expected_output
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
        '  if [ "$HEAD_CHANGED" = yes ] && [ -s "$RUNNER_TEMP/partner-files.jsonl" ]; then\n'
        '    printf "base-sha\\tupdated-head\\n"\n'
        "  else\n"
        '    printf "base-sha\\thead-sha\\n"\n'
        "  fi\n"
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
            "BASE_REF": base_ref,
            "DEFAULT_BRANCH": "main",
            "HEAD_CHANGED": "yes" if head_changed else "no",
        },
    )
    files = tmp_path / "partner-files.jsonl"
    messages, state = run_notice(tmp_path, monkeypatch, files)
    assert output.read_text() == expected_output
    if partner_changes:
        expected = sorted([A, B, removed, moved_in, moved_out, renamed])
        assert json.loads(state.read_text())["files"] == expected
        (message,) = messages
        assert [
            line[2:] for line in message.splitlines() if line.startswith("- ")
        ] == expected
    else:
        assert messages == []
        assert not state.exists()


@pytest.fixture
def git_repo(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("The notice uses Git to attribute stacked changes")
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


def test_stacked_notice_drops_automatic_merges_and_keeps_edits_and_renames(
    git_repo, tmp_path, monkeypatch
):
    repo, git, write = git_repo
    folder = A.rsplit("/", 1)[0]
    inherited_add = f"{folder}/added by main.yaml"
    inherited_remove = f"{folder}/removed by main.yaml"
    inherited_in = f"{folder}/moved in by main.yaml"
    inherited_out = f"{folder}/moved out by main.yaml"
    own_after_merge = f"{folder}/changed after merge.yaml"
    own_in = f"{folder}/moved in by branch.yaml"
    own_out = f"{folder}/moved out by branch.yaml"
    branch_remove = f"{folder}/added by parent.yaml"
    middle = "one\ntwo\nthree\nfour\nfive\n"
    write(
        {
            A: "Original from main\n",
            B: "Original header\n" + middle + "Original footer\n",
            inherited_remove: "This test will be removed by main\n",
            inherited_out: "Main's outgoing test\n",
            own_out: "Branch's outgoing test\n",
            "docs/from-main.yaml": "Main's incoming test\n",
            "docs/from-branch.yaml": "Branch's incoming test\n",
        }
    )
    git("commit", "-m", "Common history")
    git("branch", "base")
    write(
        {
            B: "Main changed header\n" + middle + "Original footer\n",
            inherited_add: "This test was added by main\n",
            own_after_merge: "First added by main\n",
        }
    )
    git("rm", inherited_remove)
    git("mv", "docs/from-main.yaml", inherited_in)
    git("mv", inherited_out, "docs/out-by-main.yaml")
    git("commit", "-m", "Change partner tests on main")
    git("switch", "base")
    write(
        {
            A: "Parent changed the test\n",
            B: "Original header\n" + middle + "Parent changed footer\n",
            branch_remove: "Only on the parent branch\n",
        }
    )
    git("commit", "-m", "Parent changes")
    git("switch", "-c", "child")
    git("merge", "--no-edit", "main")
    assert (
        repo / B
    ).read_text() == "Main changed header\n" + middle + "Parent changed footer\n"
    write({A: "Original from main\n", own_after_merge: "Then edited by the child\n"})
    git("rm", branch_remove)
    git("mv", "docs/from-branch.yaml", own_in)
    git("mv", own_out, "docs/out-by-branch.yaml")
    git("commit", "-m", "Restore and move partner tests on the PR branch")
    git("update-ref", "refs/partner-notice/base", "base")
    git("update-ref", "refs/partner-notice/head", "child")
    git("update-ref", "refs/partner-notice/main", "main")

    changes = [
        {"partner": path, "paths": [path]}
        for path in [
            A,
            B,
            inherited_add,
            inherited_remove,
            branch_remove,
            own_after_merge,
        ]
    ] + [
        {"partner": partner, "paths": [partner, other]}
        for partner, other in [
            (inherited_in, "docs/from-main.yaml"),
            (inherited_out, "docs/out-by-main.yaml"),
            (own_in, "docs/from-branch.yaml"),
            (own_out, "docs/out-by-branch.yaml"),
        ]
    ]
    files = tmp_path / "partner-files.jsonl"
    files.write_text("".join(json.dumps(change) + "\n" for change in changes))
    messages, state = run_notice(
        tmp_path, monkeypatch, files, PARTNER_HISTORY=str(repo)
    )

    (message,) = messages
    expected = sorted([A, branch_remove, own_after_merge, own_in, own_out])
    assert json.loads(state.read_text())["files"] == expected
    assert [
        line[2:] for line in message.splitlines() if line.startswith("- ")
    ] == expected


def test_conflict_resolution_to_mains_version_is_still_a_pr_edit(git_repo):
    repo, git, write = git_repo
    write({A: "Common version\n"})
    git("commit", "-m", "Common history")
    git("branch", "base")
    write({A: "Main version\n"})
    git("commit", "-m", "Main edit")
    git("switch", "base")
    write({A: "Parent version\n"})
    git("commit", "-m", "Parent edit")
    git("switch", "-c", "child")
    assert git("merge", "--no-edit", "main", check=False).returncode == 1
    write({A: "Main version\n"})
    git("commit", "-m", "Resolve the partner test conflict")
    git("update-ref", "refs/partner-notice/base", "base")
    git("update-ref", "refs/partner-notice/head", "child")
    git("update-ref", "refs/partner-notice/main", "main")

    changes = [{"partner": A, "paths": [A]}]
    assert notice.without_main_imports(changes, str(repo)) == changes


def test_commits_already_on_main_are_not_pr_edits(git_repo):
    repo, git, write = git_repo
    write({A: "Common version\n", B: "Common version\n"})
    git("commit", "-m", "Common history")
    git("branch", "base")
    write({A: "Main version\n"})
    git("commit", "-m", "Main edit")
    git("switch", "base")
    write({"docs/parent.md": "Parent change\n"})
    git("commit", "-m", "Parent edit")
    # The child is rebuilt on the newer main before its parent branch is.
    git("switch", "-c", "child", "main")
    git("cherry-pick", "base")
    write({B: "Child version\n"})
    git("commit", "-m", "Child edit")
    git("update-ref", "refs/partner-notice/base", "base")
    git("update-ref", "refs/partner-notice/head", "child")
    git("update-ref", "refs/partner-notice/main", "main")

    changes = [{"partner": path, "paths": [path]} for path in [A, B]]
    assert notice.without_main_imports(changes, str(repo)) == changes[1:]


def test_a_pr_on_main_drops_files_that_match_main(tmp_path, monkeypatch, capsys):
    folder = A.rsplit("/", 1)[0]
    moved = f"{folder}/moved.yaml"
    gone = f"{folder}/gone.yaml"
    moved_in = f"{folder}/moved in.yaml"
    tree = tmp_path / "partner-main-tree.json"
    tree.write_text(
        json.dumps(
            {
                "truncated": False,
                "tree": [
                    {"path": "a.yaml", "type": "blob", "sha": "1"},
                    {"path": "b.yaml", "type": "blob", "sha": "2"},
                    {"path": "moved.yaml", "type": "blob", "sha": "3"},
                    {"path": "moved in.yaml", "type": "blob", "sha": "4"},
                    {"path": "nested", "type": "tree", "sha": "5"},
                ],
            }
        )
    )
    # A merged parent PR's changes: an edit, a move and a removal now on main.
    merged_parent = [
        {"partner": A, "paths": [A], "head": "1"},
        {"partner": moved, "paths": [moved, f"{folder}/before.yaml"], "head": "3"},
        {"partner": gone, "paths": [gone], "head": None},
    ]
    own = [
        {"partner": B, "paths": [B], "head": "9"},
        # A path outside the folder is not in the tree, so the move is kept.
        {"partner": moved_in, "paths": [moved_in, "docs/before.yaml"], "head": "4"},
    ]
    files = tmp_path / "partner-files.jsonl"
    files.write_text(
        "".join(json.dumps(change) + "\n" for change in merged_parent + own)
    )
    messages, state = run_notice(
        tmp_path, monkeypatch, files, PARTNER_MAIN_TREE=str(tree)
    )
    assert json.loads(state.read_text())["files"] == sorted([B, moved_in])
    (message,) = messages
    assert [line[2:] for line in message.splitlines() if line.startswith("- ")] == [
        B,
        moved_in,
    ]

    files.write_text("".join(json.dumps(change) + "\n" for change in merged_parent))
    assert (
        run_notice(tmp_path / "quiet", monkeypatch, files, PARTNER_MAIN_TREE=str(tree))[
            0
        ]
        == []
    )
    assert "The PR changes no partner files." in capsys.readouterr().out


@pytest.mark.parametrize(
    "tree", ['{"truncated": true, "tree": []}', "not JSON", None], ids=str
)
def test_an_unreadable_main_tree_keeps_partner_notice(
    tmp_path, monkeypatch, capsys, tree
):
    path = tmp_path / "partner-main-tree.json"
    if tree is not None:
        path.write_text(tree)
    files = tmp_path / "partner-files.jsonl"
    files.write_text(json.dumps({"partner": A, "paths": [A], "head": "1"}) + "\n")
    messages, _ = run_notice(tmp_path, monkeypatch, files, PARTNER_MAIN_TREE=str(path))
    (message,) = messages
    assert A in message
    assert "Reporting all listed partner changes" in capsys.readouterr().out


def test_unavailable_history_keeps_partner_notice(tmp_path, monkeypatch, capsys):
    files = tmp_path / "partner-files.jsonl"
    files.write_text(json.dumps({"partner": A, "paths": [A]}) + "\n")
    messages, _ = run_notice(
        tmp_path, monkeypatch, files, PARTNER_HISTORY=str(tmp_path / "missing")
    )
    (message,) = messages
    assert A in message
    assert "Reporting all listed partner changes" in capsys.readouterr().out


def test_the_workflow_runs_trusted_code_once_per_pr_at_a_time():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    # PyYAML reads the bare `on` key as True.
    trigger = workflow[True]["pull_request_target"]
    assert trigger == {"types": ["opened", "reopened", "synchronize"]}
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
    lookup, history, main, checkout, restore, run, save = job["steps"]
    assert lookup["id"] == "partner-files"
    assert history["if"] == "steps.partner-files.outputs.base != ''"
    assert history["env"] == {
        "BASE_SHA": "${{ steps.partner-files.outputs.base }}",
        "HEAD_SHA": "${{ steps.partner-files.outputs.head }}",
        "DEFAULT_BRANCH": "${{ github.event.repository.default_branch }}",
    }
    assert main["if"] == (
        "steps.partner-files.outputs.changed == 'true' && "
        "github.event.pull_request.base.ref == github.event.repository.default_branch"
    )
    assert run["env"]["PARTNER_MAIN_TREE"] == "${{ steps.partner-main.outputs.path }}"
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
