#!/usr/bin/env python3
"""
Selective test runner for PolicyEngine US.
Runs only tests relevant to changed files to reduce test execution time.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set

if __package__:
    from .test_batched import split_into_batches
else:
    # The workflow invokes this file directly; keep the parent runner from
    # importing policyengine_us and constructing a full model of its own.
    from test_batched import split_into_batches


SOURCE_FILE_SUFFIXES = (".py", ".yaml", ".yml")
TEST_INFRASTRUCTURE_FILES = ("run_selective_tests.py", "test_batched.py")
# pytest exits 5 when a path collects no tests (see pytest.ExitCode).
PYTEST_NO_TESTS_COLLECTED = 5
CRITICAL_TEST_TRIGGER_FILES = ("pyproject.toml", "requirements", "Makefile")
STOP_TEST_DIRS = frozenset(
    {
        Path("policyengine_us/tests/policy/baseline"),
        Path("policyengine_us/tests/policy/contrib"),
        Path("policyengine_us/tests/policy/reform"),
        Path("policyengine_us/tests"),
    }
)
# Directory targets that Quick Feedback leaves to the sharded full-suite jobs.
# A target is deferred when it is one of these directories or lies under one:
# the full suite runs policy/contrib/congress one proposal per subprocess with
# --workers 1 because a single proposal batch (tlaib) peaks around 15 GB, which
# is more than the 16 GB Quick Feedback runner survives (PR #9497, run
# 35042783076, "The runner has received a shutdown signal").
QUICK_FEEDBACK_DEFERRED_DIRS = frozenset(
    {
        "policyengine_us/tests/microsimulation",
        "policyengine_us/tests/policy/baseline/household",
        "policyengine_us/tests/policy/baseline/gov/ssa",
        "policyengine_us/tests/policy/contrib/congress",
        "policyengine_us/tests/policy/reform",
    }
)


def is_quick_feedback_deferred(test_path: str) -> bool:
    """True for a directory target that is a deferred directory or sits inside one.

    File targets are never deferred: a directly changed test file runs in its
    own subprocess, which is exactly the bound the deferral protects.
    """
    if Path(test_path).is_file():
        return False
    normalized = test_path.rstrip("/")
    return any(
        normalized == deferred or normalized.startswith(deferred + "/")
        for deferred in QUICK_FEEDBACK_DEFERRED_DIRS
    )


class SelectiveTestRunner:
    def __init__(self, base_branch: str = "master"):
        self.base_branch = base_branch
        self.max_test_targets = int(os.environ.get("SELECTIVE_TEST_MAX_TARGETS", "25"))
        self.max_test_files = int(os.environ.get("SELECTIVE_TEST_MAX_FILES", "250"))
        # Cap on the direct-file fallback: each YAML test file loads the full
        # tax-benefit system inside ONE coverage-instrumented process, so a
        # broad PR (e.g. 13 contrib suites) accumulates memory until the
        # GitHub runner dies. Beyond this many direct files, defer to the
        # sharded full-suite jobs instead.
        self.max_direct_test_files = int(
            os.environ.get("SELECTIVE_TEST_MAX_DIRECT_FILES", "8")
        )

        # Define regex patterns for matching files to tests
        # Paths that contain only aggregation lists and should not
        # trigger any tests (the Full Suite already covers them).
        self.skip_patterns = [
            r"policyengine_us/parameters/gov/states/household/",
            # Registry files only import reforms; the Full Suite covers them.
            r"policyengine_us/reforms/reforms\.py$",
            r"policyengine_us/reforms/[^/]+/__init__\.py$",
            # Lock files have no test relevance.
            r"uv\.lock$",
        ]

        self.test_patterns = [
            # Rule 1: Match gov folders (excluding states and contrib) to their test directories
            {
                "file_pattern": r"policyengine_us/(parameters|variables)/gov/(?!states/|contrib/)([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/\2",
            },
            # Rule 2: Match state-specific changes to state tests
            {
                "file_pattern": r"policyengine_us/(parameters|variables)/gov/states/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/states/\2",
            },
            # Also match state changes in local directories
            {
                "file_pattern": r"policyengine_us/(parameters|variables)/gov/local/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/local/\2",
            },
            # Match state-specific reforms to state-specific contrib tests
            {
                "file_pattern": r"policyengine_us/reforms/states/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/contrib/states/\1",
            },
            # Match reforms in specific organization folders to their contrib test folders
            # (exclude states/, congress/, and local/ which have their own patterns below)
            {
                "file_pattern": r"policyengine_us/reforms/(?!states/|congress/|local/)([^/]+)/",
                "test_pattern": r"policyengine_us/tests/policy/contrib/\1",
            },
            # Match reforms in specific congress member folders
            {
                "file_pattern": r"policyengine_us/reforms/congress/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/contrib/congress/\1",
            },
            # Match reforms in specific local jurisdiction folders
            {
                "file_pattern": r"policyengine_us/reforms/local/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/contrib/local/\1",
            },
            # Match general reforms to reform tests
            {
                "file_pattern": r"policyengine_us/reforms/",
                "test_pattern": r"policyengine_us/tests/policy/reform",
            },
            # Match contrib parameters to contrib tests
            {
                "file_pattern": r"policyengine_us/parameters/contrib/",
                "test_pattern": r"policyengine_us/tests/policy/contrib",
            },
            # Match gov/contrib/states parameters to state-specific contrib tests
            {
                "file_pattern": r"policyengine_us/parameters/gov/contrib/states/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/contrib/states/\1",
            },
            # Match gov/contrib parameters to their specific contrib subfolder tests
            {
                "file_pattern": r"policyengine_us/parameters/gov/contrib/(?!states/)([^/]+)/",
                "test_pattern": r"policyengine_us/tests/policy/contrib/\1",
            },
            # Match household variables to household tests
            {
                "file_pattern": r"policyengine_us/variables/household/",
                "test_pattern": r"policyengine_us/tests/policy/baseline/household",
            },
            # Match household variables to microsimulation tests (for dataset-level tests)
            {
                "file_pattern": r"policyengine_us/variables/household/",
                "test_pattern": r"policyengine_us/tests/microsimulation",
            },
            # Match reforms in specific states
            {
                "file_pattern": r"policyengine_us/reforms/states/([^/]+)",
                "test_pattern": r"policyengine_us/tests/policy/contrib/states/\1",
            },
        ]

        # Additional patterns for specific components within gov
        self.component_patterns = [
            # IRS components
            {
                "file_pattern": r"gov/irs/credits/ctc",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/irs/credits/ctc",
            },
            {
                "file_pattern": r"gov/irs/credits/earned_income",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/irs/credits/earned_income",
            },
            # USDA components
            {
                "file_pattern": r"gov/usda/snap",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/usda/snap",
            },
            {
                "file_pattern": r"gov/usda/wic",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/usda/wic",
            },
            # HHS components
            {
                "file_pattern": r"gov/hhs/medicaid",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/hhs/medicaid",
            },
            {
                "file_pattern": r"gov/hhs/tanf",
                "test_pattern": r"policyengine_us/tests/policy/baseline/gov/hhs/tanf",
            },
        ]

    @staticmethod
    def run_git_command(*args):
        return subprocess.run(["git", *args], capture_output=True, text=True)

    @staticmethod
    def get_output_lines(result) -> Set[str]:
        return {line for line in result.stdout.splitlines() if line}

    @staticmethod
    def is_supported_source_file(path: str) -> bool:
        return path.endswith(SOURCE_FILE_SUFFIXES)

    @staticmethod
    def is_test_file(path: str) -> bool:
        return path.startswith("policyengine_us/tests/") and path.endswith(
            SOURCE_FILE_SUFFIXES
        )

    @staticmethod
    def is_test_infrastructure_file(path: str) -> bool:
        return Path(path).name in TEST_INFRASTRUCTURE_FILES

    def get_direct_changed_tests(self, changed_files: Set[str]) -> Set[str]:
        return {
            file
            for file in changed_files
            if self.is_test_file(file)
            and not self.is_test_infrastructure_file(file)
            and Path(file).exists()
        }

    def get_diff_files(self, base_ref: str):
        result = self.run_git_command("diff", f"{base_ref}...HEAD", "--name-only")
        if result.returncode == 0:
            return self.get_output_lines(result)
        print(f"Could not diff against {base_ref}")
        return None

    def get_uncommitted_changes(self) -> Set[str]:
        changed_files = set()

        staged = self.get_output_lines(
            self.run_git_command("diff", "--cached", "--name-only")
        )
        if staged:
            changed_files.update(staged)
            print(f"  Found {len(staged)} staged changes")

        unstaged = self.get_output_lines(self.run_git_command("diff", "--name-only"))
        if unstaged:
            changed_files.update(unstaged)
            print(f"  Found {len(unstaged)} unstaged changes")

        untracked = {
            file
            for file in self.get_output_lines(
                self.run_git_command("ls-files", "--others", "--exclude-standard")
            )
            if self.is_supported_source_file(file)
        }
        if untracked:
            changed_files.update(untracked)
            print(f"  Found {len(untracked)} untracked Python/YAML files")

        return changed_files

    def get_changed_files(self) -> Set[str]:
        """Get list of changed files compared to base branch."""
        try:
            # Check if we're in a git repository
            git_dir_result = self.run_git_command("rev-parse", "--git-dir")

            if git_dir_result.returncode != 0:
                print(f"Error: Not in a git repository. Error: {git_dir_result.stderr}")
                return set()

            # Check if we're in GitHub Actions
            github_event_name = os.environ.get("GITHUB_EVENT_NAME")
            github_base_ref = os.environ.get("GITHUB_BASE_REF")

            if github_event_name == "pull_request" and github_base_ref:
                # We're in a GitHub Actions PR build
                print(f"Detected GitHub Actions PR build against {github_base_ref}")

                # GitHub Actions already has the base branch fetched
                changed_files = self.get_diff_files(f"origin/{github_base_ref}")
                if changed_files is not None:
                    return changed_files

            # Try to fetch the base branch (but don't fail if offline)
            fetch_result = self.run_git_command("fetch", "origin", self.base_branch)

            if fetch_result.returncode != 0:
                print(f"Warning: Could not fetch from origin (working offline?)")

            for base_ref in (f"origin/{self.base_branch}", self.base_branch):
                changed_files = self.get_diff_files(base_ref)
                if changed_files is not None:
                    return changed_files

            print("Falling back to uncommitted changes...")
            return self.get_uncommitted_changes()

        except subprocess.CalledProcessError as e:
            print(f"Error running git command: {e}")
            print(f"Command: {e.cmd}")
            print(f"Output: {e.output if hasattr(e, 'output') else 'N/A'}")
            return set()
        except Exception as e:
            print(f"Unexpected error: {e}")
            return set()

    def map_files_to_tests(self, changed_files: Set[str]) -> Set[str]:
        """Map changed files to relevant test paths using regex patterns."""
        test_paths = set()

        for file in changed_files:
            # Changed test files are already the most precise signal.
            if self.is_test_file(file):
                if not self.is_test_infrastructure_file(file) and Path(file).exists():
                    test_paths.add(file)
                continue

            # Skip non-Python and non-YAML files unless they're critical
            if not self.is_supported_source_file(file) and not any(
                critical in file for critical in CRITICAL_TEST_TRIGGER_FILES
            ):
                continue

            # Skip files that are aggregation-only and need no
            # selective tests (the Full Suite already covers them).
            if any(re.search(sp, file) for sp in self.skip_patterns):
                continue

            # Check against regex patterns
            for pattern in self.test_patterns:
                match = re.search(pattern["file_pattern"], file)
                if match:
                    test_path = match.expand(pattern["test_pattern"])
                    test_paths.add(test_path)

                    # Also check for more specific component patterns
                    for comp_pattern in self.component_patterns:
                        if re.search(comp_pattern["file_pattern"], file):
                            test_paths.add(comp_pattern["test_pattern"])

        # Filter out non-existent paths and return
        existing_test_paths = set()
        for path in test_paths:
            if Path(path).exists():
                existing_test_paths.add(path)
            else:
                # Try to find the closest existing parent directory
                path_obj = Path(path)
                while path_obj.parent != path_obj:
                    # Stop walking if we've reached a base test directory
                    if path_obj in STOP_TEST_DIRS:
                        break
                    if path_obj.exists() and path_obj.is_dir():
                        # Check if this directory contains test files
                        if any(path_obj.glob("**/test_*.py")) or any(
                            path_obj.glob("**/*_test.py")
                        ):
                            existing_test_paths.add(str(path_obj))
                            break
                    path_obj = path_obj.parent

        return existing_test_paths

    def count_test_files(self, test_paths: Set[str]) -> int:
        total = 0
        for path in test_paths:
            path_obj = Path(path)
            if path_obj.is_file():
                total += 1
            elif path_obj.is_dir():
                total += sum(
                    1
                    for file in path_obj.rglob("*")
                    if file.is_file() and file.suffix in SOURCE_FILE_SUFFIXES
                )
        return total

    @staticmethod
    def get_changed_python_coverage_patterns(changed_files: Set[str]) -> List[str]:
        return [
            file
            for file in changed_files
            if file.endswith(".py") and "/tests/" not in file
        ]

    def get_untested_sources(
        self, source_files: List[str], test_paths: Set[str]
    ) -> List[str]:
        """Source files that map to tests, none of which are in this run.

        limit_test_paths defers slow directories and narrows broad changes
        to their directly changed tests, so some files' tests run only in
        the full suite. Coverage of those files here would count their
        untouched lines as uncovered.
        """
        return [
            file
            for file in source_files
            if (mapped := self.map_files_to_tests({file})) and not mapped & test_paths
        ]

    def limit_test_paths(
        self, test_paths: Set[str], changed_files: Set[str]
    ) -> Set[str]:
        deferred_paths = {
            path for path in test_paths if is_quick_feedback_deferred(path)
        }
        if deferred_paths:
            deferred_list = ", ".join(sorted(deferred_paths))
            print(
                "\nQuick Feedback is deferring slow directory target(s) "
                f"to the full suite jobs: {deferred_list}."
            )
            test_paths = test_paths - deferred_paths

        total_test_files = self.count_test_files(test_paths)
        if (
            len(test_paths) <= self.max_test_targets
            and total_test_files <= self.max_test_files
        ):
            return test_paths

        direct_changed_tests = self.get_direct_changed_tests(changed_files)
        bounded_test_paths = direct_changed_tests | {
            path for path in test_paths if Path(path).is_file()
        }

        print(
            "\nSelective test scope is too broad for quick feedback "
            f"({len(test_paths)} targets / ~{total_test_files} test files)."
        )
        if len(bounded_test_paths) > self.max_direct_test_files:
            print(
                f"Even the directly changed tests are too many for one "
                f"quick-feedback process ({len(bounded_test_paths)} files > "
                f"{self.max_direct_test_files}); deferring to the sharded "
                "full suite jobs, which run them all."
            )
            return set()
        if bounded_test_paths:
            print(
                "Running only directly changed tests and explicit file targets; "
                "the full suite jobs provide exhaustive coverage."
            )
            return bounded_test_paths

        print(
            "No directly changed tests were found, so Quick Feedback will skip "
            "broad directory-level selective tests and defer to the full suites."
        )
        return set()

    @staticmethod
    def get_test_batches(test_path: str) -> List[List[str]]:
        """Split selected structural test folders without changing their scope."""
        path = Path(test_path)
        policy_tests = Path("policyengine_us/tests/policy").resolve()
        if not path.is_dir() or not any(
            path.resolve().is_relative_to(policy_tests / suite)
            for suite in ("contrib", "reform")
        ):
            return [[test_path]]

        # Reuse Full Suite's per-file YAML batches, including nested .yml files.
        batches = split_into_batches(path, 1, mode="per-file")
        # Core's ordinary directory collector also discovers Python tests.
        # Keep pytest's default patterns, excluding support modules unless
        # they were selected explicitly as a file target.
        python_tests = sorted(
            {
                file
                for pattern in ("test_*.py", "*_test.py")
                for file in path.rglob(pattern)
                if file.is_file()
            }
        )
        return batches + [[str(file)] for file in python_tests]

    def run_tests(
        self,
        test_paths: Set[str],
        verbose: bool = False,
        with_coverage: bool = False,
        changed_files: Set[str] = None,
    ) -> int:
        """Run pytest on specified test paths."""
        if not test_paths:
            print("No relevant tests found for changed files.")
            return 0

        print(f"Running tests for {len(test_paths)} test locations:")
        for path in sorted(test_paths):
            print(f"  - {path}")

        # Construct pytest command
        if with_coverage:
            # Only track coverage for the specific files that changed in the PR
            include_patterns = []
            if changed_files:
                # Only include Python files that were actually changed (excluding test directories)
                changed_py_files = self.get_changed_python_coverage_patterns(
                    changed_files
                )
                untested = self.get_untested_sources(changed_py_files, test_paths)
                if untested:
                    print(
                        f"Leaving {len(untested)} changed source file(s) out of "
                        "coverage; their tests run only in the full suite:"
                    )
                    for file in sorted(untested):
                        print(f"  - {file}")
                tested_py_files = [
                    file for file in changed_py_files if file not in untested
                ]
                if tested_py_files:
                    include_patterns = tested_py_files
                elif untested:
                    print(
                        "No changed source file is tested in this run; running "
                        "tests without coverage."
                    )
                    with_coverage = False
                else:
                    print(
                        "No changed Python source files; running tests without "
                        "coverage."
                    )
                    with_coverage = False

        if with_coverage:
            # Use coverage to run the tests
            # First check if coverage is importable
            try:
                import coverage

                print(f"Coverage version: {coverage.__version__}")
            except ImportError as e:
                print(f"ERROR: Coverage module not found: {e}")
                print("Please ensure coverage is installed: pip install coverage")
                return 1

            if not changed_files:
                # Fallback to directory-based patterns if no changed files provided
                for test_path in test_paths:
                    base_test_path = test_path
                    if Path(test_path).is_file():
                        base_test_path = str(Path(test_path).parent)
                    # Convert test path to variable path
                    if "tests/policy/baseline/" in base_test_path:
                        var_path = base_test_path.replace(
                            "tests/policy/baseline/", "variables/"
                        )
                        include_patterns.append(f"{var_path}/**/*.py")
                        include_patterns.append(f"{var_path}/*.py")
                    elif "tests/policy/reform/" in base_test_path:
                        include_patterns.append("policyengine_us/reforms/**/*.py")
                        include_patterns.append("policyengine_us/reforms/*.py")
                    elif "tests/policy/contrib/" in base_test_path:
                        include_patterns.append(
                            "policyengine_us/parameters/contrib/**/*.py"
                        )
                        include_patterns.append(
                            "policyengine_us/parameters/contrib/*.py"
                        )

        if with_coverage:
            base_cmd = [
                sys.executable,
                "-m",
                "coverage",
                "run",
                "-a",
                "--branch",
            ]

            # Add --include flag to only track relevant files
            if include_patterns:
                include_pattern = ",".join(include_patterns)
                base_cmd.extend(["--include", include_pattern])

            base_cmd.extend(
                [
                    "-m",
                    "policyengine_core.scripts.policyengine_command",
                    "test",
                    "-c",
                    "policyengine_us",
                ]
            )
        else:
            base_cmd = [
                sys.executable,
                "-m",
                "policyengine_core.scripts.policyengine_command",
                "test",
                "-c",
                "policyengine_us",
            ]

        # Run locations sequentially, splitting contrib/reform folders one
        # file per subprocess. Reform systems accumulate for the life of a
        # process, so even one selected folder can exceed runner memory.
        # Coverage's -a flag appends results across the invocations.
        worst_returncode = 0
        for test_path in sorted(test_paths):
            for batch in self.get_test_batches(test_path):
                cmd = base_cmd + batch
                print(f"\nRunning command: {' '.join(cmd)}")
                result = subprocess.run(cmd)
                if result.returncode == PYTEST_NO_TESTS_COLLECTED:
                    # A changed support module is not a failing test.
                    print(f"No tests collected in {batch}; nothing to run there.")
                    continue
                if result.returncode != 0:
                    worst_returncode = result.returncode

        return worst_returncode

    def run_all_tests(self) -> int:
        """Run all tests (fallback option)."""
        print("Running all tests...")
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "policyengine_us/tests"]
        )
        return result.returncode

    def generate_test_plan(self, changed_files: Set[str]) -> Dict[str, List[str]]:
        """Generate a detailed test plan showing which tests will run for which files."""
        test_plan = {}

        for file in changed_files:
            if not self.is_supported_source_file(file):
                continue

            file_tests = sorted(self.map_files_to_tests({file}))

            if file_tests:
                test_plan[file] = file_tests

        return test_plan


def main():
    parser = argparse.ArgumentParser(
        description="Run only relevant tests based on changed files"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all tests regardless of changes",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument(
        "--base-branch",
        default="master",
        help="Base branch to compare against (default: master)",
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="Show test plan without running tests",
    )
    parser.add_argument(
        "--files",
        nargs="+",
        help="Manually specify changed files instead of using git diff",
    )
    parser.add_argument(
        "--uncommitted",
        action="store_true",
        help="Test only uncommitted changes (staged and unstaged)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show debug information about git state",
    )
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="Run tests with coverage measurement",
    )

    args = parser.parse_args()

    runner = SelectiveTestRunner(base_branch=args.base_branch)

    # Debug mode - show git status
    if args.debug:
        print("Git repository information:")
        subprocess.run(["git", "status"])
        print("\nCurrent branch:")
        result = subprocess.run(
            ["git", "branch", "--show-current"], capture_output=True, text=True
        )
        print(result.stdout.strip())
        print("\nBase branch exists?")
        result = subprocess.run(
            ["git", "rev-parse", "--verify", f"origin/{args.base_branch}"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            print(f"  origin/{args.base_branch}: exists")
        else:
            print(f"  origin/{args.base_branch}: NOT FOUND")
            # Check for master
            result = subprocess.run(
                ["git", "rev-parse", "--verify", "origin/master"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                print(f"  origin/master: exists (use --base-branch master)")
        print()

    if args.all:
        sys.exit(runner.run_all_tests())

    # Get changed files
    if args.files:
        changed_files = set(args.files)
    else:
        # Check if we should override the comparison method
        if args.uncommitted:
            # Get only uncommitted changes
            changed_files = set()

            # Staged changes
            result = subprocess.run(
                ["git", "diff", "--cached", "--name-only"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                files = result.stdout.strip().split("\n")
                changed_files.update(f for f in files if f)

            # Unstaged changes
            result = subprocess.run(
                ["git", "diff", "--name-only"], capture_output=True, text=True
            )
            if result.returncode == 0:
                files = result.stdout.strip().split("\n")
                changed_files.update(f for f in files if f)

            print(f"Testing uncommitted changes only...")
        else:
            changed_files = runner.get_changed_files()

    if not changed_files:
        print("No changed files detected.")
        print("\nTry one of these options:")
        print("  --uncommitted    Test only uncommitted changes")
        print("  --all            Run all tests")
        print("  --debug          Show git repository information")
        print("  --files FILE...  Manually specify files to test")
        sys.exit(0)

    print(f"Detected {len(changed_files)} changed files:")
    for file in sorted(changed_files):
        print(f"  - {file}")

    if args.plan:
        # Show test plan
        test_plan = runner.generate_test_plan(changed_files)
        print("\nTest execution plan:")
        for file, tests in test_plan.items():
            print(f"\n{file}:")
            for test in tests:
                print(f"  → {test}")
        sys.exit(0)

    # Map to test paths and run tests
    mapped_paths = runner.map_files_to_tests(changed_files)
    if not mapped_paths:
        print("\nNo relevant tests found for changed files.")
        sys.exit(0)

    test_paths = runner.limit_test_paths(mapped_paths, changed_files)
    if test_paths != mapped_paths:
        # A draft runs this script without the full suite jobs beside it.
        print(
            "\nOn a draft pull request, the full suite jobs start only when it is "
            "marked ready for review."
        )
    if not test_paths:
        print("\nNo tests ran.")
        sys.exit(0)

    sys.exit(
        runner.run_tests(
            test_paths,
            verbose=args.verbose,
            with_coverage=args.coverage,
            changed_files=changed_files if args.coverage else None,
        )
    )


if __name__ == "__main__":
    main()
