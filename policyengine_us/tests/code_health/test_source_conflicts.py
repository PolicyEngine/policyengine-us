"""Tie PolicyEngine-US code to the shared source-conflict register.

When sources conflict, PolicyEngine-US follows the principles in
CONTRIBUTING.md ("Source conflicts"): the statute over a form, instructions,
a manual or stated agency practice (forms and instructions fill gaps where the
statute is silent); a Treasury regulation as binding; and the administering
agency's reading where the text leaves a true tie. Each such choice is an
entry in the register PolicyEngine-US shares with Axiom
(``known-source-conflicts.yaml`` in TheAxiomFoundation/rulespec-us; field
reference in that repository's tools/README.md). The code that makes the
choice says so at the deciding line:

    # Source conflict us-hi:claim-of-right-deduction-floor

This test reads a vendored copy of the register, pinned by commit and sha256
(``source_conflicts/pin.yaml`` at the repository root; refresh it with
``scripts/update_source_conflicts.py``), so CI never depends on a moving
branch. Comments are read syntax-aware: Python comment tokens, and YAML
comments exactly as PyYAML's own scanner skips them. A file whose comments
cannot be read (it doesn't tokenize or parse) fails the guard. Invariants,
checked on every run:

1. The vendored copy is byte-identical to what its pin names (sha256), and
   the pin names rulespec-us at a full commit.
2. Every comment in policyengine_us/{variables,parameters,reforms} that
   starts like a marker ("# Source conflict ...", in any case, with any
   number of #s and any separator or none between the words) is a
   well-formed marker on its own comment line, names a registered entry, and
   that entry lists the marker's file as a PolicyEngine/policyengine-us
   implementation.
3. Every PolicyEngine/policyengine-us implementation that the register says
   cites its entry (``cites_entry: true``) exists here and still carries its
   marker.
4. Ratchet: comments that read like a source conflict ("the instructions
   say", "in practice", "discrepancy", ...) in files with no marker may not
   change in number, file by file. A file with any valid marker is exempt, so
   the ratchet does not prove every conflict or deciding line in it is marked.
5. Backlog: ``source_conflicts/candidates.yaml`` lists every known conflict
   not yet registered. Each candidate has a well-formed, unique global id that
   is not yet in the register (registering one removes it from the backlog),
   valid kinds, states and years, https links, and code paths that are files
   git tracks here (no absolute path, no `..`, no hidden component such as
   .git or .github). The file is public: its raw text (comments and keys
   included) and every parsed value and key (escapes, binary, sets) carry no
   decision-queue ids, session ids, local paths or email addresses.
6. No file under ``source_conflicts/sources/`` contains a bot-manager marker
   in its raw bytes, or a base64 token that decodes to UUID + "$" + IPv4 in
   its raw bytes or after one round of percent-decoding.

These are structural checks: they tie markers, the register and the backlog
together; they do not judge whether code follows a statute. rulespec-us's own
``verify`` checks the other half at pinned commits: that each listed file and
test exists and that each ``cites_entry`` claim matches whether the file names
the entry.
"""

from __future__ import annotations

import base64
import binascii
import functools
import hashlib
import io
import re
import subprocess
import tokenize
from collections import Counter
from ipaddress import IPv4Address
from pathlib import Path
from urllib.parse import quote, unquote_to_bytes

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
FOLDER = REPO_ROOT / "source_conflicts"
REGISTER = FOLDER / "known-source-conflicts.yaml"
PIN = FOLDER / "pin.yaml"
CANDIDATES = FOLDER / "candidates.yaml"
SOURCES = FOLDER / "sources"
THIS_REPO = "PolicyEngine/policyengine-us"
SCANNED = (
    "policyengine_us/variables",
    "policyengine_us/parameters",
    "policyengine_us/reforms",
)

GLOBAL_ID = r"[a-z]{2}(?:-[a-z0-9]+)*:[a-z0-9]+(?:-[a-z0-9]+)*"
# The one spelling of a marker, alone on its comment line.
MARKER_RE = re.compile(rf"# Source conflict ({GLOBAL_ID})")
# A comment that starts like a marker: "source conflict" in any case, with
# any number of #s, and any separator (space, hyphen, underscore, dash, dot,
# zero-width space) or none between the words; either followed by something
# shaped like a global id (after an
# optional colon, and with "conflicts" too) or not followed by a colon or a
# letter. Prose such as "Source conflict: the plan says ..." or "Source
# conflicts are registered ..." is not one, and counts toward the ratchet.
ATTEMPT_RE = re.compile(
    r"""(?ix)
    \#+\s*source[\W_]*conflict
    (?: s?\s*:?\s*[a-z]{2}(?:-[a-z0-9]+)*:[a-z0-9]   # an id, however introduced
      | (?![\w:])(?!\s*:)                           # or no prose after it
    )
    """
)

# Comment lines that read like a disagreement between sources.
CONFLICT_COMMENT_RE = re.compile(
    r"""(?ix)
      discrepanc
    | \bsource[\s_-]*conflict
    | \bcontrary\ to\b
    | \bdepart(s|ed|ing)?\ from\b
    | \b(law|statute|statutory\ text|code|regulation|rule)\s+(says|said|states|provides)\b.{0,80}\b(but|while|whereas|however)\b
    | \b(form|instructions?|worksheet|booklet|manual|guidance|calculator)\s+(says|say|said|states|state|uses|use|tells?)\b
    | \bin\ practice\b
    | \bconflicts?\ with\b
    | \binconsistent\ with\b
    | \bwe\ (apply|follow|use)\s+(the\ )?(form|instructions?|worksheet|booklet|manual)\b
    | \brather\ than\ the\ (statute|law|form|instructions?)\b
    | \b(statute|law)\s+is\s+silent\b
    """
)

# Files with conflict-sounding comments and no marker, and how many such
# lines each has. A new file or a higher count fails, so reword a comment that
# describes no conflict. A real conflict stays: record it as a candidate and add
# or raise its line here in the same PR, and the line goes when the marker lands
# (CONTRIBUTING.md, "Source conflicts"). A lower count must be recorded here too.
KNOWN_UNMARKED: dict[str, int] = {
    "policyengine_us/parameters/gov/states/in/fssa/ccdf/age_group/kindergarten_ends_at_school_start.yaml": 1,
    "policyengine_us/variables/gov/states/nd/tax/property/renters_refund/nd_renters_refund_income.py": 1,
    "policyengine_us/parameters/gov/hhs/medicaid/eligibility/categories/parent/income_limit.yaml": 1,
    "policyengine_us/parameters/gov/states/va/dmas/medicaid/lifc/income_limit/group1/main.yaml": 1,
    "policyengine_us/parameters/gov/states/va/dmas/medicaid/lifc/income_limit/group1/additional.yaml": 1,
    "policyengine_us/parameters/gov/states/va/dmas/medicaid/lifc/income_limit/group2/main.yaml": 1,
    "policyengine_us/parameters/gov/states/va/dmas/medicaid/lifc/income_limit/group2/additional.yaml": 1,
    "policyengine_us/parameters/gov/states/va/dmas/medicaid/lifc/income_limit/group3/main.yaml": 1,
    "policyengine_us/parameters/gov/states/va/dmas/medicaid/lifc/income_limit/group3/additional.yaml": 1,
    "policyengine_us/variables/gov/states/ar/tax/income/deductions/standard/ar_standard_deduction_indiv.py": 1,
    "policyengine_us/variables/gov/states/ar/tax/income/deductions/standard/ar_standard_deduction_joint.py": 1,
    "policyengine_us/variables/gov/states/ar/tax/income/low_income/ar_low_income_tax_joint.py": 1,
    "policyengine_us/variables/gov/states/az/tax/income/credits/az_increased_excise_tax_credit.py": 1,
    "policyengine_us/variables/gov/usda/snap/income/deductions/shelter/snap_energy_assistance_helpers.py": 1,
    "policyengine_us/variables/gov/states/ca/tax/income/credits/ca_renter_credit.py": 1,
    "policyengine_us/variables/gov/states/ca/tax/income/credits/earned_income/ca_eitc_eligible.py": 1,
    "policyengine_us/parameters/gov/states/ca/tax/income/credits/renter/income_cap.yaml": 1,
    "policyengine_us/parameters/gov/irs/ald/charitable_contributions/cap.yaml": 1,
    "policyengine_us/parameters/gov/irs/credits/residential_clean_energy/fuel_cell_cap_per_kw.yaml": 1,
    "policyengine_us/parameters/gov/irs/income/exemption/overtime/hce_salary_threshold.yaml": 1,
    "policyengine_us/parameters/gov/irs/income/exemption/overtime/salary_basis_threshold.yaml": 1,
    "policyengine_us/parameters/gov/irs/indexing/medical_care_c_cpi_u.yaml": 1,
    "policyengine_us/parameters/gov/states/ar/ade/oec/sra/rates/no_copay_smi_threshold.yaml": 1,
    "policyengine_us/parameters/gov/states/ca/cpuc/income_sources.yaml": 1,
    "policyengine_us/parameters/gov/states/ca/hbex/premium_subsidy/fpl_limit.yaml": 1,
    "policyengine_us/parameters/gov/states/co/doi/premium_assistance/amount/additional_member.yaml": 1,
    "policyengine_us/parameters/gov/states/co/doi/premium_assistance/amount/first_member.yaml": 1,
    "policyengine_us/parameters/gov/states/fl/commerce/liheap/payment/base_amount.yaml": 1,
    "policyengine_us/parameters/gov/states/ma/hic/connector_care/fpl_floor.yaml": 1,
    "policyengine_us/parameters/gov/states/me/dhhs/tanf/dependent_child_age_limit/student.yaml": 1,
    "policyengine_us/parameters/gov/states/mo/tax/income/deductions/federal_income_tax/ignored_credits.yaml": 1,
    "policyengine_us/parameters/gov/states/mt/tax/income/subtractions/disability_income/cap.yaml": 1,
    "policyengine_us/parameters/gov/states/or/ohcs/liheap/payment/income_band.yaml": 1,
    "policyengine_us/parameters/gov/states/sd/dss/liheap/income/limits/table/in_effect.yaml": 1,
    "policyengine_us/parameters/gov/states/tn/tax/property/elderly_property_tax_relief/nontaxable_income/sources.yaml": 1,
    "policyengine_us/parameters/gov/states/ut/dwf/ccap/copay/income_limits.yaml": 1,
    "policyengine_us/parameters/gov/states/vt/tax/income/agi/student_loan_interest/income_limit.yaml": 1,
    "policyengine_us/parameters/gov/states/wi/tax/income/credits/homestead/income/disqualified_loss_sources.yaml": 1,
    "policyengine_us/parameters/gov/states/wy/dws/unemployment_insurance/wba/max_amount.yaml": 1,
    "policyengine_us/parameters/gov/states/wy/dws/unemployment_insurance/wba/min_amount.yaml": 1,
    "policyengine_us/parameters/gov/territories/pr/tax/income/credits/earned_income/eligibility/min.yaml": 1,
    "policyengine_us/parameters/gov/territories/pr/tax/income/credits/earned_income/eligibility/separate_filer.yaml": 1,
    "policyengine_us/parameters/gov/territories/pr/tax/income/credits/earned_income/phase_in_rate.yaml": 1,
    "policyengine_us/parameters/gov/territories/pr/tax/income/credits/earned_income/phase_out/rate.yaml": 1,
    "policyengine_us/parameters/gov/territories/pr/tax/income/gradual_adjustment/exemption_rate.yaml": 1,
    "policyengine_us/parameters/gov/territories/pr/tax/income/gradual_adjustment/threshold.yaml": 1,
    "policyengine_us/parameters/gov/usda/snap/eligibility/waiting_period/subject_immigration_statuses.yaml": 1,
    "policyengine_us/reforms/states/mn/walz/mn_walz_hf1938.py": 1,
    "policyengine_us/variables/gov/irs/credits/ctc/refundable/ctc_credit_limit_worksheet_b_applies.py": 1,
    "policyengine_us/variables/gov/irs/credits/earned_income/eitc_relevant_investment_income.py": 1,
    "policyengine_us/variables/gov/irs/credits/earned_income/eligibility/eitc_eligible.py": 1,
    "policyengine_us/variables/gov/irs/tax_unit_is_required_to_file_under_section_6012.py": 1,
    "policyengine_us/variables/gov/local/ca/cc/ga/ca_cc_general_assistance_maximum_grant.py": 1,
    "policyengine_us/variables/gov/local/ca/cc/ga/eligibility/ca_cc_general_assistance_eligible.py": 1,
    "policyengine_us/variables/gov/local/ny/nyc/tax/income/credits/household/nyc_household_credit.py": 2,
    "policyengine_us/variables/gov/states/ar/ade/oec/sra/rates/ar_sra_daily_copay.py": 1,
    "policyengine_us/variables/gov/states/ca/hbex/premium_subsidy/ca_premium_subsidy_applicable_percentage.py": 1,
    "policyengine_us/variables/gov/states/ct/tax/income/rebate/ct_child_tax_rebate.py": 1,
    "policyengine_us/variables/gov/states/fl/commerce/liheap/eligibility/fl_liheap_eligible.py": 1,
    "policyengine_us/variables/gov/states/fl/commerce/liheap/eligibility/fl_liheap_income_limit.py": 1,
    "policyengine_us/variables/gov/states/fl/commerce/liheap/fl_liheap.py": 1,
    "policyengine_us/variables/gov/states/hi/tax/income/credits/cdcc/hi_cdcc_qualifying_individuals.py": 1,
    "policyengine_us/variables/gov/states/hi/tax/income/subtractions/hi_student_loan_interest_adjustment.py": 1,
    "policyengine_us/variables/gov/states/ky/dcbs/liheap/ky_liheap.py": 1,
    "policyengine_us/variables/gov/states/mn/dcyf/mfip/income/earned/mn_mfip_dependent_care_deduction.py": 1,
    "policyengine_us/variables/gov/states/mn/tax/income/amt/mn_amt_taxable_income.py": 1,
    "policyengine_us/variables/gov/states/mn/tax/income/deductions/mn_itemized_deductions.py": 1,
    "policyengine_us/variables/gov/states/nd/tax/income/subtractions/nd_stillborn_subtraction.py": 1,
    "policyengine_us/variables/gov/states/nj/tax/income/credits/eitc/nj_childless_eitc_age_eligible.py": 1,
    "policyengine_us/variables/gov/states/nm/tax/income/exemptions/nm_medical_expense_exemption.py": 1,
    "policyengine_us/variables/gov/states/ny/tax/income/credits/ny_household_credit_potential.py": 2,
    "policyengine_us/variables/gov/states/pa/tax/income/forgiveness/pa_tax_forgiveness_eligible.py": 1,
    "policyengine_us/variables/gov/states/sc/tax/income/subtractions/retirement/sc_retirement_deduction_survivors.py": 1,
    "policyengine_us/variables/gov/states/vt/tax/income/credits/cdcc/vt_low_income_cdcc_eligible.py": 1,
    "policyengine_us/variables/gov/territories/pr/tax/income/pr_agi.py": 1,
    "policyengine_us/variables/gov/hhs/medicaid/eligibility/categories/adult/meets_medicaid_adult_group_child_coverage_requirement.py": 1,
}


def _code_files():
    for root in SCANNED:
        for path in sorted((REPO_ROOT / root).rglob("*")):
            if path.suffix in (".py", ".yaml") and path.is_file():
                yield path


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


class Unscannable(Exception):
    """A scanned file whose comments cannot be read; the guard fails closed."""


def _python_comments(text: str):
    """(line, comment, inline) for each comment token; inline means code
    precedes it on its line. Strings that look like comments are not tokens."""

    found = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                row, col = token.start
                # The token's own physical line: str.splitlines() would also
                # break on form feeds and Unicode separators and shift rows.
                found.append(
                    (row, token.string.strip(), bool(token.line[:col].strip()))
                )
    except (tokenize.TokenError, SyntaxError, IndentationError) as error:
        raise Unscannable(f"cannot tokenize: {error}") from error
    return found


# PyYAML's line breaks (YAML 1.1), as its reader counts lines.
YAML_LINE_BREAK_RE = re.compile("\r\n|[\r\n\x85\u2028\u2029]")


class _CommentRecorder(yaml.BaseLoader):
    """PyYAML's own scanner, noting where it skips each comment, so the guard
    sees exactly the comments YAML does. The overrides repeat PyYAML 6's
    methods with one added `_note()`."""

    def __init__(self, stream):
        super().__init__(stream)
        self.comment_starts = []

    def _note(self):
        if self.peek() == "#":
            # The absolute index, not the column: the reader does not advance
            # its column over U+FEFF, so columns drift after an embedded BOM.
            self.comment_starts.append((self.line, self.index))

    def scan_to_next_token(self):
        if self.index == 0 and self.peek() == "\ufeff":
            self.forward()
        found = False
        while not found:
            while self.peek() == " ":
                self.forward()
            self._note()
            if self.peek() == "#":
                while self.peek() not in "\0\r\n\x85\u2028\u2029":
                    self.forward()
            if self.scan_line_break():
                if not self.flow_level:
                    self.allow_simple_key = True
            else:
                found = True

    def scan_block_scalar_ignored_line(self, start_mark):
        while self.peek() == " ":
            self.forward()
        self._note()
        return super().scan_block_scalar_ignored_line(start_mark)

    def scan_directive_ignored_line(self, start_mark):
        while self.peek() == " ":
            self.forward()
        self._note()
        return super().scan_directive_ignored_line(start_mark)


def _yaml_comments(text: str):
    """(line, comment, inline) for each comment PyYAML's scanner skips."""

    text = text.removeprefix("\ufeff")
    loader = _CommentRecorder(text)
    try:
        while loader.check_event():  # the parser, so malformed YAML fails closed
            loader.get_event()
    except yaml.YAMLError as error:
        raise Unscannable(f"cannot scan YAML: {error}") from error
    finally:
        loader.dispose()
    found = []
    for row, index in loader.comment_starts:
        start = max(
            (m.end() for m in YAML_LINE_BREAK_RE.finditer(text, 0, index)), default=0
        )
        end = YAML_LINE_BREAK_RE.search(text, index)
        comment = text[index : end.start() if end else len(text)].strip()
        found.append((row + 1, comment, bool(text[start:index].strip("\ufeff \t"))))
    return found


@functools.lru_cache(maxsize=None)
def _cached_comments(path: Path):
    """The file's comments, or the Unscannable error (scanned once a run)."""

    text = path.read_text(encoding="utf-8-sig", errors="replace")
    try:
        return list(
            _python_comments(text) if path.suffix == ".py" else _yaml_comments(text)
        )
    except Unscannable as error:
        return error


def _comments(path: Path):
    found = _cached_comments(path)
    if isinstance(found, Unscannable):
        raise found
    return found


def _load():
    payload = yaml.safe_load(REGISTER.read_text(encoding="utf-8"))
    entries = {}
    for entry in payload["entries"]:
        entries[f"{entry['jurisdiction']}:{entry['id']}"] = entry
    return payload, entries


def _our_implementations(entry):
    return [
        item
        for item in entry.get("implementations") or []
        if item.get("repo") == THIS_REPO
    ]


def _classify(comment: str, inline: bool):
    """The global id of a well-formed marker, "malformed" for anything that
    starts like one but isn't exactly one alone on its line, else None."""

    if not ATTEMPT_RE.match(comment):
        return None
    match = MARKER_RE.fullmatch(comment)
    if match is None or inline:
        return "malformed"
    return match.group(1)


def _markers():
    found = []  # (global id, relative path, line number)
    malformed = []
    for path in _code_files():
        try:
            comments = _comments(path)
        except Unscannable as error:
            malformed.append(f"{_relative(path)}: {error}")
            continue
        for number, comment, inline in comments:
            kind = _classify(comment, inline)
            if kind == "malformed":
                malformed.append(f"{_relative(path)}:{number}: {comment}")
            elif kind is not None:
                found.append((kind, _relative(path), number))
    return found, malformed


def test_vendored_register_matches_its_pin():
    pin = yaml.safe_load(PIN.read_text(encoding="utf-8"))
    assert pin["repo"] == "TheAxiomFoundation/rulespec-us"
    assert pin["path"] == "known-source-conflicts.yaml"
    assert re.fullmatch(r"[0-9a-f]{40}", pin["commit"])
    assert hashlib.sha256(REGISTER.read_bytes()).hexdigest() == pin["sha256"], (
        "The vendored register differs from its pin. Refresh both with "
        "`python scripts/update_source_conflicts.py --commit <rulespec-us commit>`; "
        "never edit the copy by hand."
    )


def test_vendored_register_has_unique_global_ids():
    payload, entries = _load()
    assert payload["version"] == 1
    assert len(entries) == len(payload["entries"])


def test_markers_are_well_formed():
    _, malformed = _markers()
    assert not malformed, (
        "Write a source-conflict marker exactly as `# Source conflict <jurisdiction>:<id>`, "
        "with single spaces, alone on its own comment line (not after code):\n"
        + "\n".join(malformed)
    )


def test_every_marker_names_a_registered_entry_that_lists_its_file():
    _, entries = _load()
    markers, _ = _markers()
    problems = []
    for global_id, path, number in markers:
        entry = entries.get(global_id)
        if entry is None:
            problems.append(
                f"{path}:{number}: {global_id} is not in the vendored register. Add the entry to "
                "rulespec-us known-source-conflicts.yaml first, then bump the pin."
            )
        elif path not in {item.get("path") for item in _our_implementations(entry)}:
            problems.append(
                f"{path}:{number}: {global_id} does not list {path} as a {THIS_REPO} implementation."
            )
    assert not problems, "\n".join(problems)


def test_registered_implementations_carry_their_marker():
    _, entries = _load()
    markers, _ = _markers()
    marked = {(global_id, path) for global_id, path, _ in markers}
    problems = []
    for global_id, entry in entries.items():
        for item in _our_implementations(entry):
            if not item.get("cites_entry"):
                continue  # not merged here yet, or not marked yet: verify reports it upstream
            path = item["path"]
            if not (REPO_ROOT / path).is_file():
                problems.append(
                    f"{global_id}: {path} no longer exists; update the register's implementation."
                )
            elif (global_id, path) not in marked:
                problems.append(
                    f"{global_id}: {path} has lost its `# Source conflict {global_id}` marker."
                )
    assert not problems, "\n".join(problems)


def _unmarked_conflict_comments() -> Counter:
    counts: Counter = Counter()
    for path in _code_files():
        try:
            comments = _comments(path)
        except Unscannable:
            continue  # test_markers_are_well_formed reports it
        if any(
            MARKER_RE.fullmatch(comment) and not inline
            for _, comment, inline in comments
        ):
            continue
        for _, comment, _ in comments:
            if CONFLICT_COMMENT_RE.search(comment):
                counts[_relative(path)] += 1
    return counts


def test_conflict_sounding_comments_do_not_grow():
    counts = _unmarked_conflict_comments()
    grown = {
        path: count
        for path, count in counts.items()
        if count > KNOWN_UNMARKED.get(path, 0)
    }
    shrunk = {
        path: count
        for path, count in KNOWN_UNMARKED.items()
        if counts.get(path, 0) < count
    }
    assert not grown, (
        "These files gained comments that read like a conflict between sources, with no "
        "`# Source conflict <jurisdiction>:<id>` marker. If a statute and a form, instructions, manual or "
        "agency practice disagree, record it in source_conflicts/candidates.yaml (unless the "
        "pinned register already lists it) and add or raise the file's KNOWN_UNMARKED line in "
        "this PR; the register entry and the marker come after "
        'it merges (CONTRIBUTING.md, "Source conflicts"). '
        f"Otherwise reword the comment. Files and counts: {grown}"
    )
    assert not shrunk, (
        "These files now have fewer unmarked conflict-sounding comments; lower or delete "
        f"their KNOWN_UNMARKED counts to: { {path: counts.get(path, 0) for path in shrunk} }"
    )


@pytest.mark.parametrize(
    ("comment", "matches"),
    [
        (
            '# Law says "less than" but tax form says "$x or less". We apply form rules.',
            True,
        ),
        ("# The line 11j instructions say to consider each business", True),
        ("# In practice the change takes effect in 2025, not October 2024.", True),
        ("# discrepancy: legal statute doesn't include minimum age", True),
        ("# Hawaii's count departs from the federal one", True),
        ("# Source conflict: CCDF State Plan 2.3.1(b) describes a waiver", True),
        ("# Source-conflict: the plan and the manual differ", True),
        ("# Sum the head's and spouse's wages.", False),
        ("# See 26 USC 32(c)(2).", False),
    ],
)
def test_conflict_comment_pattern(comment, matches):
    assert bool(CONFLICT_COMMENT_RE.search(comment)) == matches


def test_marker_pattern():
    assert MARKER_RE.fullmatch("# Source conflict us-hi:claim-of-right-deduction-floor")
    assert not ATTEMPT_RE.match("# Source conflict: the plan and the manual disagree")
    assert not ATTEMPT_RE.match("# Source conflicts are registered in rulespec-us")
    assert not ATTEMPT_RE.match(
        "# Source conflict: NY: the plan and the statute differ"
    )
    for bad in (
        "# Source conflict us-hi",
        "# Source conflict US-HI:x",
        "# Source conflict us-hi:Bad_Id",
        "# Source conflict us-hi:x see the register",
        "# Source  conflict us-hi:missing",
        "# Source\tconflict us-hi:missing",
        "#Source conflict us-hi:missing",
        "# source conflict us-hi:missing",
        # Review of 371dd6ce: these escaped every check.
        "# Source-conflict us-hi:missing",
        "# Sourceconflict us-hi:missing",
        "# Source_conflict us-hi:missing",
        "# Source  conflict: us-hi:missing",
        "# Source conflicts us-hi:missing",
        "## Source conflict us-hi:missing",
        "# Source conflict: us-hi:missing",
        # Review of 1b816488 (P3-7): any separator between the words.
        "# Source\u2014conflict us-hi:missing",
        "# Source.conflict us-hi:missing",
        "# Source\u200bconflict us-hi:missing",
    ):
        assert ATTEMPT_RE.match(bad) and not MARKER_RE.fullmatch(bad), bad


@pytest.mark.parametrize(
    ("comment", "inline", "kind"),
    [
        (
            "# Source conflict us-hi:claim-of-right-deduction-floor",
            False,
            "us-hi:claim-of-right-deduction-floor",
        ),
        ("# Source conflict us-hi:claim-of-right-deduction-floor", True, "malformed"),
        ("# Source  conflict us-hi:x", False, "malformed"),
        ("# Source conflict: the plan says otherwise", False, None),
        ("# Sum the wages.", True, None),
    ],
)
def test_marker_classification(comment, inline, kind):
    assert _classify(comment, inline) == kind


def test_comments_are_read_syntax_aware():
    python = (
        'DOC = """\n# Source conflict us-hi:inside-a-string\n"""\n'
        "x = 1  # Source conflict us-hi:inline\n"
        "# Source conflict us-hi:own-line\n"
    )
    assert [(n, c, i) for n, c, i in _python_comments(python)] == [
        (4, "# Source conflict us-hi:inline", True),
        (5, "# Source conflict us-hi:own-line", False),
    ]
    yaml_text = (
        "description: |\n"
        "  # Source conflict us-hi:inside-a-block-scalar\n"
        "  more text\n"
        "values:\n"
        "  2024-01-01: 1 # Source conflict us-hi:inline\n"
        "  title: 'a # not a comment'\n"
        "# Source conflict us-hi:own-line\n"
    )
    assert [(n, c, i) for n, c, i in _yaml_comments(yaml_text)] == [
        (5, "# Source conflict us-hi:inline", True),
        (7, "# Source conflict us-hi:own-line", False),
    ]


@pytest.mark.parametrize(
    ("text", "comments"),
    [
        # Review of 371dd6ce: a quote inside a plain scalar opens nothing.
        (
            "description: The '90s rule # Source conflict us-hi:x\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            "- don't # Source conflict us-hi:x\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        # Escaped quotes do not close a quoted scalar.
        ("title: 'Hawaii''s # Source conflict us-hi:x'\n", []),
        ('note: "a \\"b\\" # Source conflict us-hi:x"\n', []),
        # A quoted scalar that spans lines hides a # at the start of the next.
        (
            'note: "first line\n  # still the string"\nother: 1 # real\n',
            [(3, "# real", True)],
        ),
        # Flow collections and sequence items open quotes.
        ("values: ['a # b', \"c # d\"] # real\n", [(1, "# real", True)]),
        ("- 'a # b' # real\n", [(1, "# real", True)]),
        ("key: 'a' # real\n", [(1, "# real", True)]),
        # A comma or bracket in a plain scalar opens nothing (seen in a real title).
        (
            'title: Text (strikes "and before January 1, 2031,") # real\n',
            [(1, "# real", True)],
        ),
        # A bracket inside a plain scalar opens no flow collection either.
        ("title: see [a, 'b # c'] # real\n", [(1, "# c'] # real", True)]),
        ("values: [\n  'a # b',\n  c] # real\n", [(3, "# real", True)]),
        # Review of 1b816488 (P3-1): comments a hand-written scanner missed.
        (
            "key: 'a'# Source conflict us-hi:x\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            'key: "a"# Source conflict us-hi:x\n',
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            "key: [1]# Source conflict us-hi:x\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            "key: {a: 1}# Source conflict us-hi:x\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            "key: [1,# Source conflict us-hi:x\n  2]\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            "key: [# Source conflict us-hi:x\n  1]\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        (
            "key: |\n    text\n  # Source conflict us-hi:x\nother: 1\n",
            [(3, "# Source conflict us-hi:x", False)],
        ),
        (
            "key: !!str |\n  'tis\nother: 1 # Source conflict us-hi:x\nz: it's\n",
            [(3, "# Source conflict us-hi:x", True)],
        ),
        (
            "description: The rule\n  'tis odd # Source conflict us-hi:x\nlabel: Hawaii's rule\n",
            [(2, "# Source conflict us-hi:x", True)],
        ),
        (
            "\ufeff# Source conflict us-hi:x\nkey: 1\n",
            [(1, "# Source conflict us-hi:x", False)],
        ),
        # Review of c5b524bd (R4-1): BOMs inside the text do not shift the comment.
        (
            '# Source conflict us-hi:registered\nkey: "a\ufeff\ufeffb" # Source conflict us-hi:missing\n',
            [
                (1, "# Source conflict us-hi:registered", False),
                (2, "# Source conflict us-hi:missing", True),
            ],
        ),
        # A comment on a block scalar's header line.
        (
            "key: |  # Source conflict us-hi:x\n  text\n",
            [(1, "# Source conflict us-hi:x", True)],
        ),
        # Quoted text after a tag, an anchor or a complex key is not a comment.
        ("key: !!str 'a # Source conflict us-hi:x'\n", []),
        ('key: &a "a # Source conflict us-hi:x"\n', []),
        ("? 'a # Source conflict us-hi:x'\n: 1\n", []),
    ],
)
def test_yaml_quotes(text, comments):
    assert _yaml_comments(text) == comments
    # Each found comment is one YAML ignores: cutting it leaves the same value.
    lines = text.split("\n")
    for number, comment, _ in comments:
        lines[number - 1] = lines[number - 1][: lines[number - 1].rindex(comment)]
    load = lambda text: yaml.load(text.removeprefix("\ufeff"), Loader=yaml.BaseLoader)  # noqa: E731
    assert load("\n".join(lines)) == load(text)


def test_an_unscannable_file_is_reported_as_malformed(monkeypatch):
    path = REPO_ROOT / "policyengine_us" / "variables" / "example.py"
    monkeypatch.setitem(globals(), "_code_files", lambda: iter([path]))

    def unreadable(_):
        raise Unscannable("cannot tokenize: example")

    monkeypatch.setitem(globals(), "_comments", unreadable)
    assert _markers()[1] == [
        "policyengine_us/variables/example.py: cannot tokenize: example"
    ]


def test_an_unscannable_real_file_fails_the_guard(tmp_path, monkeypatch):
    # Review of c5b524bd (R4-2): the real read, cache and error hand-off,
    # _cached_comments -> _comments -> _markers, on an actual file.
    broken = tmp_path / "policyengine_us" / "parameters" / "broken.yaml"
    broken.parent.mkdir(parents=True)
    broken.write_text('note: "never closed\n')
    monkeypatch.setitem(globals(), "REPO_ROOT", tmp_path)
    monkeypatch.setitem(globals(), "_code_files", lambda: iter([broken]))
    try:
        malformed = _markers()[1]
    finally:
        _cached_comments.cache_clear()
    assert len(malformed) == 1
    assert malformed[0].startswith(
        "policyengine_us/parameters/broken.yaml: cannot scan YAML"
    )


def test_unscannable_files_fail_closed():
    # Review of 1b816488 (P3-2): a file whose comments cannot be read must
    # fail the guard, not pass with no comments.
    for text in ('note: "never closed\n', "key: [1, 2\n", "a: b: c\n"):
        with pytest.raises(Unscannable):
            _yaml_comments(text)
    for text in (
        'NOTE = "a\x0bb"\n\x0b\nx = 1  # Source conflict us-hi:probe\n',
        "def f(:\n    pass\n",
    ):
        with pytest.raises(Unscannable):
            _python_comments(text)


def test_python_rows_survive_unusual_line_separators():
    # Review of 371dd6ce: str.splitlines() also splits on \f and \u2028, which
    # shifted rows and made an inline marker read as an own-line one.
    text = 'NOTE = "a\u2028b"\n\x0c\nx = 1  # Source conflict us-hi:inline\n'
    assert list(_python_comments(text)) == [(3, "# Source conflict us-hi:inline", True)]


@pytest.mark.parametrize(
    ("years", "ok"),
    [
        ({"from": 2022, "to": 2025, "type": "tax"}, True),
        ({"from": 2024, "type": "calendar"}, True),
        ({"type": "tax"}, False),
        ({"from": "2022", "type": "tax"}, False),
        ({"from": 2022, "to": "2025", "type": "tax"}, False),
        ({"from": 2025, "to": 2022, "type": "tax"}, False),
        ({"from": 2025, "type": "program"}, False),
        ({"from": 2025, "type": "tax", "until": 2026}, False),
        ("2022-2025", False),
    ],
)
def test_year_rules(years, ok):
    assert (_year_problems(years) == []) == ok


@pytest.mark.parametrize(
    ("path", "ok"),
    [
        ("policyengine_us/tests/code_health/test_source_conflicts.py", True),
        ("/etc/passwd", False),
        ("../outside.py", False),
        ("policyengine_us/../../outside.py", False),
        ("policyengine_us/no_such_file.py", False),
        (".git/HEAD", False),
        (".github/PULL_REQUEST_TEMPLATE.md", False),
        ("", False),
        (None, False),
    ],
)
def test_code_paths_must_be_files_in_this_repository(path, ok):
    assert _inside_repository(path) == ok


def test_code_paths_must_be_tracked(monkeypatch):
    # Review of 371dd6ce: an untracked or ignored file passes locally and fails in CI.
    path = "policyengine_us/tests/code_health/test_source_conflicts.py"
    assert _inside_repository(path)
    monkeypatch.setitem(globals(), "_tracked_files", lambda: frozenset())
    assert not _inside_repository(path)


# ---------------------------------------------------------------------------
# The backlog of known conflicts not yet registered

SOURCE_KINDS = {
    "statute",
    "regulation",
    "rulemaking",
    "form",
    "instructions",
    "worksheet",
    "manual",
    "guidance",
    "policy",
    "plan",
    "calculator",
    "agency-practice",
}
FOLLOWS = {"statute", "conflicting-source", "gap-fill", "not-modelled", "unknown"}
STATES = {"ruled", "open", "unreviewed"}
YEAR_TYPES = {"calendar", "tax", "federal-fiscal", "state-fiscal", "program"}
PRIVATE = (
    # Not inside a longer token of letters or digits; an underscore join
    # (queue_d1234, d1234_ruling) still counts.
    (
        re.compile(r"(?<![a-z0-9])d[0-9]{3,6}(?![0-9])", re.IGNORECASE),
        "a decision-queue id",
    ),
    (re.compile(r"\blocal_[0-9a-f]{8}", re.IGNORECASE), "a session id"),
    (
        # A bare UUID; one inside a URL path (/files/<uuid>/x.pdf) is public.
        re.compile(
            r"(?<![\w/=-])[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![\w/-])",
            re.IGNORECASE,
        ),
        "a session id",
    ),
    (
        re.compile(
            r"(?:/Users/|/home/|/private/|/tmp/|/var/folders/|\$HOME/|(?<![\w.])~/)"
        ),
        "a local path",
    ),
    (re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z][\w.-]*"), "an email address"),
)


def _candidates():
    return yaml.safe_load(CANDIDATES.read_text(encoding="utf-8"))["candidates"]


def _strings(value, label):
    """Every string in a parsed YAML value: mapping keys, bytes (`!!binary`),
    and the members of lists, tuples and sets (`!!set`, `!!pairs`, `!!omap`)."""

    if isinstance(value, str):
        yield label, value
    elif isinstance(value, bytes):
        yield label, value.decode("utf-8", "replace")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key, f"{label} (key)")
            yield from _strings(item, f"{label}.{key}")
    elif isinstance(value, (list, tuple, set, frozenset)):
        for index, item in enumerate(value):
            yield from _strings(item, f"{label}[{index}]")


def test_candidate_values_are_not_cut_short_by_comments():
    text = CANDIDATES.read_text(encoding="utf-8")
    lines = text.splitlines()
    truncated = []
    for token in yaml.scan(text):
        if isinstance(token, yaml.tokens.ScalarToken) and token.plain:
            end = token.end_mark
            if lines[end.line][end.column :].lstrip().startswith("#"):
                truncated.append(end.line + 1)
    assert not truncated, f"Quote values in candidates.yaml on lines {truncated}"


def test_candidates_have_unique_well_formed_ids():
    ids = [item["id"] for item in _candidates()]
    assert all(re.fullmatch(GLOBAL_ID, global_id) for global_id in ids), ids
    duplicated = sorted(
        global_id for global_id, count in Counter(ids).items() if count > 1
    )
    assert not duplicated, duplicated


def test_candidates_are_not_yet_registered():
    _, entries = _load()
    registered = sorted(set(entries) & {item["id"] for item in _candidates()})
    assert not registered, (
        f"These are registered now; delete them from candidates.yaml: {registered}"
    )


def test_nd_renters_refund_candidate_can_be_pinned_without_citing_entry():
    global_id = "us-nd:renters-refund-medicare-part-b"
    candidate = next((item for item in _candidates() if item["id"] == global_id), None)
    if candidate is None:
        return  # registered implementations are checked by the marker tests
    for path in candidate["pe_us"]["code"]:
        assert global_id not in (REPO_ROOT / path).read_text(encoding="utf-8"), (
            f"{path}: the initial implementation pin uses cites_entry: false; "
            "do not cite the id until the registered marker is added."
        )


@pytest.mark.parametrize(
    "global_id",
    [
        "us-hi:ui-taxable-wage-base-2010-rounding",
        "us-ok:ui-taxable-wage-base-2026",
    ],
)
def test_pending_ui_wage_base_candidates_do_not_cite_their_entry(global_id):
    # The initial register pin requires cites_entry: false. The external
    # verifier reads raw file text, so even an informal candidate comment
    # containing the ID counts. Registered entries use the marker guards.
    _, entries = _load()
    if global_id in entries:
        return
    candidate = next(item for item in _candidates() if item["id"] == global_id)
    paths = candidate["pe_us"]["code"]
    assert paths
    for path in paths:
        assert global_id not in (REPO_ROOT / path).read_text(encoding="utf-8"), path


PENDING_SNAP_BBCE_NET_TEST_CANDIDATES = (
    "us-al:snap-bbce-net-income-test",
    "us-hi:snap-bbce-net-income-test",
    "us-ky:snap-ece-net-income-test",
    "us-ne:snap-bbce-net-income-test",
    "us-ok:snap-bbce-net-income-test",
    "us-ga:snap-bbce-net-income-test",
    "us-la:snap-bbce-net-income-test",
    "us-nm:snap-bbce-net-income-test",
    "us-ri:snap-bbce-net-income-test",
    "us-ar:snap-bbce-net-income-test",
    "us-id:snap-bbce-net-income-test",
    "us-in:snap-bbce-net-income-test",
    "us-ms:snap-bbce-net-income-test",
    "us-nd:snap-bbce-net-income-test",
    "us-co:snap-bbce-net-income-test",
)


def test_pending_snap_bbce_net_test_candidates_do_not_cite_their_entry():
    # The initial register pin requires cites_entry: false, and the external
    # verifier reads raw file text, so the BBCE flag files name no candidate
    # id until the registered marker is added. One test for every id, so the
    # candidate file is parsed once.
    _, entries = _load()
    candidates = {item["id"]: item for item in _candidates()}
    for global_id in PENDING_SNAP_BBCE_NET_TEST_CANDIDATES:
        if global_id in entries:
            continue
        paths = candidates[global_id]["pe_us"]["code"]
        assert paths, global_id
        for path in paths:
            text = (REPO_ROOT / path).read_text(encoding="utf-8")
            assert global_id not in text, f"{path} names {global_id}"


def test_pending_ok_ui_wage_base_candidate_overview_does_not_cite_its_entry():
    # The annual benefit overview describes the same reading but does not
    # hold a deciding line, so it is not in the candidate's pe_us.code list.
    global_id = "us-ok:ui-taxable-wage-base-2026"
    _, entries = _load()
    if global_id in entries:
        return
    path = (
        REPO_ROOT
        / "policyengine_us/variables/gov/states/ok/oesc/unemployment_insurance/ok_ui.py"
    )
    assert global_id not in path.read_text(encoding="utf-8"), path


@pytest.mark.parametrize(
    ("global_id", "path"),
    [
        (
            "us:snap-bbce-income-chart-rounding",
            "policyengine_us/variables/gov/hhs/tanf/non_cash/tanf_non_cash_gross_income_limit.py",
        ),
        (
            "us:snap-minimum-allotment-rounding-base",
            "policyengine_us/variables/gov/usda/snap/snap_min_allotment.py",
        ),
    ],
)
def test_snap_rounding_candidates_are_not_cited_before_registration(global_id, path):
    _, entries = _load()
    if global_id in entries:
        # The follow-up PR may now mark the deciding line.
        return
    # The initial implementation pin must say cites_entry: false. The
    # rulespec-us verifier reads raw file text, not just formal markers.
    assert global_id not in (REPO_ROOT / path).read_text(encoding="utf-8")


def test_candidate_fields():
    problems = []
    for item in _candidates():
        label = item.get("id")
        for key in ("id", "program", "question", "sources", "pe_us", "state"):
            if key not in item:
                problems.append(f"{label}: {key} is required")
        if item.get("state") not in STATES:
            problems.append(f"{label}: state must be one of {sorted(STATES)}")
        pe_us = item.get("pe_us") or {}
        if pe_us.get("follows") not in FOLLOWS:
            problems.append(f"{label}: pe_us.follows must be one of {sorted(FOLLOWS)}")
        years = item.get("years")
        if years is not None:
            problems.extend(f"{label}: {problem}" for problem in _year_problems(years))
        sources = item.get("sources") or []
        if len(sources) < 2:
            problems.append(f"{label}: a conflict needs at least two sources")
        for source in sources:
            if source.get("kind") not in SOURCE_KINDS:
                problems.append(
                    f"{label}: source kind {source.get('kind')!r} is not one of {sorted(SOURCE_KINDS)}"
                )
            url = source.get("url")
            if url is not None and not str(url).startswith("https://"):
                problems.append(f"{label}: source url must be https or null: {url}")
        for path in pe_us.get("code") or []:
            if not _inside_repository(path):
                problems.append(
                    f"{label}: code path {path!r} must be a relative path to a file in this repository"
                )
        for pr in pe_us.get("prs") or []:
            if not re.fullmatch(
                r"https://github\.com/PolicyEngine/policyengine-us/pull/[0-9]+", pr
            ):
                problems.append(
                    f"{label}: prs must be PolicyEngine/policyengine-us pull request URLs: {pr}"
                )
    assert not problems, "\n".join(problems)


def test_wi_school_property_credit_candidate_covers_verified_years_and_pr():
    global_id = "us-wi:school-property-credit-lookup-tables"
    _, entries = _load()
    if global_id in entries:
        return

    candidate = next(item for item in _candidates() if item["id"] == global_id)
    assert candidate["years"]["from"] <= 2021
    assert candidate["years"]["to"] >= 2025
    assert (
        "https://github.com/PolicyEngine/policyengine-us/pull/11003"
        in candidate["pe_us"]["prs"]
    )


def test_co_amt_duplication_candidate_requires_a_ruling():
    global_id = "us-co:dr0104amt-line-2-duplication-bar"
    _, entries = _load()
    if global_id in entries:
        return

    candidate = next(item for item in _candidates() if item["id"] == global_id)
    assert candidate["state"] == "open"
    assert candidate["pe_us"]["follows"] == "unknown"


def test_hsa_limit_indexing_candidate_records_the_march_ruling():
    global_id = "us:hsa-limit-indexing-windows"
    _, entries = _load()
    if global_id in entries:
        return

    candidate = next(item for item in _candidates() if item["id"] == global_id)
    assert candidate["state"] == "ruled"
    assert candidate["pe_us"]["follows"] == "statute"
    # The first register pin uses cites_entry: false and checks the file text.
    implementation = (
        REPO_ROOT / "policyengine_us/parameter_calculations/statutory_indexes.py"
    )
    assert "def hsa_index" in implementation.read_text(encoding="utf-8")
    assert global_id not in implementation.read_text(encoding="utf-8")


def test_co_amt_capture_preserves_the_instruction_and_page_context():
    capture = (FOLDER / "sources/us-co/dr0104amt-instructions-2025-p1.txt").read_text(
        encoding="utf-8"
    )
    assert capture.startswith(
        "Source: https://tax.colorado.gov/sites/tax/files/documents/"
        "DR0104AMT_2025.pdf#page=1\n"
    )
    text = " ".join(capture.split())
    assert "Instructions for Alternative Minimum Tax" in text
    assert re.search(
        r"\bdo not enter\b[^.]*\bline 2 or line 4\b[^.]*\bduplicates\b"
        r"[^.]*\bfederal alternative minimum taxable income\.",
        text,
    )
    assert text.endswith("the DR 0104AMT.")


def test_hi_ui_2010_capture_preserves_the_pre_amendment_wage_base():
    capture = (
        FOLDER / "sources/us-hi/dlir-ui-hb2169-2010-testimony-p5-excerpt.txt"
    ).read_text(encoding="utf-8")
    assert capture.startswith(
        "Source: https://data.capitol.hawaii.gov/sessions/session2010/Testimony/"
        "HB2169_HD2_TESTIMONY_LBR-WAM_02-26-10.pdf#page=2\n"
    )
    text = " ".join(capture.split())
    assert "DEPARTMENT OF LABOR AND INDUSTRIAL RELATIONS" in text
    assert (
        "Effective 1/1/2010, the taxable wage base is $38,800 "
        "based on a lower than adequate reserve fund level." in text
    )


def _year_problems(years) -> list[str]:
    if not isinstance(years, dict):
        return [
            "years must be a mapping of from, optional to, type and (for program) note"
        ]
    problems = []
    start, end = years.get("from"), years.get("to")
    if type(start) is not int:
        problems.append("years.from must be a whole year")
    if "to" in years and type(end) is not int:
        problems.append("years.to must be a whole year")
    if type(start) is int and type(end) is int and end < start:
        problems.append(f"years.to ({end}) is before years.from ({start})")
    if years.get("type") not in YEAR_TYPES:
        problems.append(f"years.type must be one of {sorted(YEAR_TYPES)}")
    if years.get("type") == "program" and not years.get("note"):
        problems.append("years.note must say what the program year is")
    unknown = set(years) - {"from", "to", "type", "note"}
    if unknown:
        problems.append(f"years has unknown keys {sorted(unknown)}")
    return problems


@functools.lru_cache(maxsize=1)
def _tracked_files() -> frozenset[str] | None:
    """Files git tracks here, or None outside a git checkout."""

    try:
        listing = subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return frozenset(listing.decode("utf-8", "surrogateescape").split("\0")) - {""}


def _inside_repository(path) -> bool:
    """A relative path to a file git tracks here: not absolute, no `..`, no
    hidden component (.git, .venv), nothing untracked or ignored."""

    if (
        not isinstance(path, str)
        or not path
        or Path(path).is_absolute()
        or any(part == ".." or part.startswith(".") for part in Path(path).parts)
    ):
        return False
    target = (REPO_ROOT / path).resolve()
    if not (target.is_relative_to(REPO_ROOT) and target.is_file()):
        return False
    tracked = _tracked_files()
    return tracked is None or Path(path).as_posix() in tracked


def _privacy_problems(raw: str, name: str) -> list[str]:
    """Private tokens in the raw text (comments and keys included) and in the
    parsed values, which YAML escapes such as "\\x641234" hide from the raw text."""

    problems = [
        f"{name}:{number} contains {what}"
        for number, line in enumerate(raw.splitlines(), 1)
        for pattern, what in PRIVATE
        if pattern.search(line)
    ]
    problems += [
        f"{label} contains {what}"
        for label, value in _strings(yaml.safe_load(raw), name)
        for pattern, what in PRIVATE
        if pattern.search(value)
    ]
    return problems


def test_candidates_are_public():
    problems = _privacy_problems(
        CANDIDATES.read_text(encoding="utf-8"), "candidates.yaml"
    )
    assert not problems, "\n".join(problems)


BOT_MANAGER_MARKERS = (
    b"__uzdbm",
    b"perfdrive",
    b"radware",
    b"shieldsquare",
    b"stormcaster",
    b"__cf_chl",
    b"_cf_chl_opt",
    b"cf_clearance",
    b"incap_ses",
    b"visid_incap",
    b"datadome",
    b"px-captcha",
)
# A UUID, dollar and IPv4 occupy 44 to 52 bytes, or 59 to 70 base64
# characters before padding. Hex digits, "-", "$" and "." encode only to
# letters and digits, so "+" and "/" end a token like any other byte. Match
# whole tokens so longer data URIs stay out.
CAPTURE_BASE64_RE = re.compile(
    rb"(?<![A-Za-z0-9])[A-Za-z0-9]{59,70}={0,2}(?![A-Za-z0-9=])"
)
CAPTURE_VISITOR_RE = re.compile(
    rb"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    rb"\$([0-9]{1,3}(?:\.[0-9]{1,3}){3})",
    re.IGNORECASE,
)


def _contains_visitor_token(text: bytes) -> bool:
    for match in CAPTURE_BASE64_RE.finditer(text):
        token = match.group()
        try:
            decoded = base64.b64decode(token + b"=" * (-len(token) % 4), validate=True)
        except binascii.Error:
            continue
        visitor = CAPTURE_VISITOR_RE.fullmatch(decoded)
        if visitor is None:
            continue
        try:
            IPv4Address(visitor[1].decode("ascii"))
        except ValueError:
            continue
        return True
    return False


def _source_capture_problems(raw: bytes, name: str) -> list[str]:
    """Report match kinds without exposing captured tokens or addresses."""

    problems = []
    lowered = raw.lower()
    if any(marker in lowered for marker in BOT_MANAGER_MARKERS):
        problems.append(f"{name} contains a bot-manager marker")
    # Decode percent escapes once, so an escaped "/" or "=" beside a token
    # ends it as the plain character would.
    texts = (raw, unquote_to_bytes(raw)) if b"%" in raw else (raw,)
    if any(_contains_visitor_token(text) for text in texts):
        problems.append(f"{name} contains a base64 UUID-dollar-IPv4 token")
    return problems


def test_source_captures_are_public():
    problems = []
    for path in sorted(SOURCES.rglob("*")):
        if path.is_file():
            problems.extend(
                _source_capture_problems(path.read_bytes(), _relative(path))
            )
    if problems:
        pytest.fail("\n".join(problems), pytrace=False)


@pytest.mark.parametrize("marker", BOT_MANAGER_MARKERS)
@pytest.mark.parametrize("uppercase", [False, True])
def test_source_capture_bot_manager_markers(marker, uppercase):
    raw = b"<script>" + (marker.upper() if uppercase else marker) + b"</script>"
    assert _source_capture_problems(raw, "capture.html") == [
        "capture.html contains a bot-manager marker"
    ]


@pytest.mark.parametrize("uppercase", [False, True])
def test_source_capture_cloudflare_challenge_options(uppercase):
    raw = b"window._cf_chl_opt = {};"
    if uppercase:
        raw = raw.upper()
    assert _source_capture_problems(raw, "capture.html") == [
        "capture.html contains a bot-manager marker"
    ]


# RFC 5737 reserves this address block for documentation.
CAPTURE_EXAMPLE = b"00000000-0000-4000-8000-000000000001$203.0.113.42"
# Page text that can surround a token, from quotes and scripts to query
# strings, URL paths, JSON-escaped and percent-encoded URLs and either end of
# a line.
CAPTURE_CONTEXTS = {
    "quoted": lambda token: b'"' + token + b'"',
    "script": lambda token: b'<script>const value = "' + token + b'";</script>',
    "url-path": lambda token: b"/a/" + token + b"/b",
    "url-path-end": lambda token: b"/a/" + token,
    "query-string": lambda token: b"/p?t=" + token + b"&x=1",
    "after-plus": lambda token: b"+" + token,
    "before-plus": lambda token: token + b"+",
    "escaped-slash": lambda token: b'"\\/' + token + b'"',
    "json-escaped-url": lambda token: (
        b'"https:\\/\\/example.gov\\/a\\/' + token + b'\\/b"'
    ),
    # quote() escapes "/", ":", "?", "=" and "&", so "%2F" or "%3D" sits
    # beside the token and any padding becomes "%3D".
    "percent-encoded-url": lambda token: quote(
        b"https://example.gov/a/" + token + b"/b", safe=""
    ).encode("ascii"),
    "percent-encoded-query": lambda token: quote(
        b"https://example.gov/p?t=" + token + b"&x=1", safe=""
    ).encode("ascii"),
    "line-start": lambda token: b"first line\n" + token + b" rest\nlast line",
    "line-end": lambda token: b"first line\nstart " + token + b"\nlast line",
}


def _capture_token(address: bytes, padded: bool) -> bytes:
    encoded = base64.b64encode(CAPTURE_EXAMPLE.rsplit(b"$", 1)[0] + b"$" + address)
    return encoded if padded else encoded.rstrip(b"=")


def test_source_capture_radware_token():
    encoded = base64.b64encode(CAPTURE_EXAMPLE)
    raw = b'<script>window.__uzdbm_2 = "' + encoded + b'";</script>'
    assert _source_capture_problems(raw, "capture.html") == [
        "capture.html contains a bot-manager marker",
        "capture.html contains a base64 UUID-dollar-IPv4 token",
    ]


@pytest.mark.parametrize(
    ("address", "unpadded_length", "padded_length"),
    [
        # IANA reserves the boundary addresses for special purposes:
        # https://www.iana.org/assignments/iana-ipv4-special-registry/
        # 36 + 1 + 7 = 44 bytes; 4 * ceil(44 / 3) = 60, minus one "=" = 59.
        pytest.param(b"0.0.0.0", 59, 60, id="shortest"),
        # 36 + 1 + 12 = 49 bytes; 4 * ceil(49 / 3) = 68, minus two "=" = 66.
        pytest.param(b"203.0.113.42", 66, 68, id="documentation"),
        # 36 + 1 + 15 = 52 bytes; 4 * ceil(52 / 3) = 72, minus two "=" = 70.
        pytest.param(b"255.255.255.255", 70, 72, id="longest"),
    ],
)
@pytest.mark.parametrize("padded", [False, True], ids=["unpadded", "padded"])
@pytest.mark.parametrize("context", CAPTURE_CONTEXTS)
def test_source_capture_encoded_visitor_without_marker(
    address, unpadded_length, padded_length, padded, context
):
    encoded = _capture_token(address, padded)
    assert len(encoded) == (padded_length if padded else unpadded_length)
    raw = CAPTURE_CONTEXTS[context](encoded)
    assert _source_capture_problems(raw, "capture.txt") == [
        "capture.txt contains a base64 UUID-dollar-IPv4 token"
    ]


@pytest.mark.parametrize(
    ("address", "start", "stop", "length"),
    [
        # The shortest token loses its last character: 59 - 1 = 58, below
        # the window.
        pytest.param(b"0.0.0.0", 0, -1, 58, id="shortest-minus-last"),
        # The longest token loses its first character: 70 - 1 = 69, and
        # 69 mod 4 = 1 leaves no valid base64 length.
        pytest.param(b"255.255.255.255", 1, None, 69, id="longest-minus-first"),
    ],
)
@pytest.mark.parametrize("context", CAPTURE_CONTEXTS)
def test_source_capture_near_miss_passes(address, start, stop, length, context):
    near_miss = _capture_token(address, padded=False)[start:stop]
    assert len(near_miss) == length
    raw = CAPTURE_CONTEXTS[context](near_miss)
    assert _source_capture_problems(raw, "capture.txt") == []


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b'<link href="/styles.css?v=203.0.113.42">',
        b"IDAPA 16.03.04.100; COMAR 10.09.24.08",
        b"window.monsido = {token: 'public-site-id'};",
        b"data:image/svg+xml;base64,"
        + base64.b64encode(b'<svg><path d="M203.0.113.42"/></svg>'),
        base64.b64encode(b"203.0.113.42"),
        base64.b64encode(CAPTURE_EXAMPLE.replace(b"$", b":")),
        base64.b64encode(CAPTURE_EXAMPLE.replace(b"4000", b"zzzz")),
        base64.b64encode(CAPTURE_EXAMPLE.replace(b".42", b".256")),
        base64.b64encode(b"prefix" + CAPTURE_EXAMPLE),
        base64.b64encode(CAPTURE_EXAMPLE + b"suffix"),
        base64.b64encode(b"\xff" * 45),
        b"A" * 61,
    ],
    ids=[
        "empty",
        "css-version",
        "citations",
        "monsido-token",
        "svg-data-uri",
        "encoded-address-alone",
        "wrong-delimiter",
        "invalid-uuid",
        "invalid-octet",
        "decoded-prefix",
        "decoded-suffix",
        "non-ascii",
        "invalid-padding",
    ],
)
def test_source_capture_benign_content(raw):
    assert _source_capture_problems(raw, "capture.html") == []


def test_source_capture_guard_reports_only_path_and_kind(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), "REPO_ROOT", tmp_path)
    monkeypatch.setitem(globals(), "SOURCES", tmp_path / "sources")
    path = tmp_path / "sources" / "nested" / "capture.bin"
    path.parent.mkdir(parents=True)
    encoded = base64.b64encode(CAPTURE_EXAMPLE)
    path.write_bytes(b'\xff__uzdbm="' + encoded + b'"')
    with pytest.raises(pytest.fail.Exception) as failure:
        test_source_captures_are_public()
    message = str(failure.value)
    assert message == (
        "sources/nested/capture.bin contains a bot-manager marker\n"
        "sources/nested/capture.bin contains a base64 UUID-dollar-IPv4 token"
    )
    assert encoded.decode("ascii") not in message
    assert CAPTURE_EXAMPLE.decode("ascii") not in message
    assert CAPTURE_EXAMPLE.split(b"$")[1].decode("ascii") not in message


@pytest.mark.parametrize(
    ("raw", "private"),
    [
        ("note: see d1234\n", True),
        ("note: see D1234\n", True),
        ("note: see d123456\n", True),
        ("# d1234\nnote: x\n", True),
        ("d1234: x\n", True),
        ('note: "\\x641234"\n', True),
        ("note: from local_1a2b3c4d\n", True),
        ("note: /Users/someone/file\n", True),
        ("note: ~/reviews/file\n", True),
        ("note: write to someone@example.org\n", True),
        # Review of 1b816488 (P3-3).
        ("note: queue_d1234\n", True),
        ("note: d1234_ruling\n", True),
        ("example: !!binary ZDEyMzQ=\n", True),
        ('example: !!set {"\\x641234": null}\n', True),
        ('example: !!pairs [{"\\x641234": x}]\n', True),
        ('example: !!omap [{a: "\\x641234"}]\n', True),
        ("note: /tmp/review/x\n", True),
        ("note: /var/folders/ab/x\n", True),
        ("note: /private/var/x\n", True),
        ("note: $HOME/reviews/x\n", True),
        ("note: 3f2a9c1e-1b2c-4d5e-8f90-123456789abc\n", True),
        ('note: {"\\x641234": x}\n', True),
        ('note: ["\\x641234"]\n', True),
        (
            "url: https://example.gov/files/0558a902-6362-47ca-8e3b-7cca3bc69b9d/a.pdf\n",
            False,
        ),
        ("note: commit 3fd12345 and d12\n", False),
        ("note: Form D-400 and section 1d1234a\n", False),
        ("url: https://example.org/d1234567\n", False),
        ("note: Form D-400\n", False),
    ],
)
def test_privacy_scan(raw, private):
    assert bool(_privacy_problems(raw, "x.yaml")) == private
