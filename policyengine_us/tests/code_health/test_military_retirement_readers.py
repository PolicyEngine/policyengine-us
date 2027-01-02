"""Benefit income flows read military_retirement_income, not the raw input.

`military_retirement_pay` is a military retiree's own pay. Military Survivor
Benefit Plan annuities are a separate input, `military_retirement_pay_survivors`
(#10182), and `military_retirement_income` adds the two. A benefit program
whose income list names only `military_retirement_pay` misses a survivor's
annuity. After the benefit lists moved to the total (#10317), open PRs still
added new lists that named the raw input, so this check fails on any new one.

Tax rules often treat a retiree's pay and a survivor's annuity differently, so
tax-side readers keep the raw input: parameter and variable files under
`gov/irs/` or under any `tax/` folder.

Checked outside the tax side:
- Parameter YAML: a block list entry `- military_retirement_pay` or a
  flow-style list containing it, unless the same file, or the partner list
  SPLIT_YAML_FILES names for it, also lists
  `military_retirement_pay_survivors`. Comments are ignored, so commented-out
  entries and comments that name the input do not count.
- Each dated parameter list that counts pension_income or taxable_pension_income
  must include the military total or both components in that same list, unless
  a program-specific source applies or PENSION_EXCEPTIONS documents the gap.
  New gaps and stale dates (now covered or removed) both fail the check.
- For SPLIT_YAML_FILES, check both lists whenever either changes. The retiree's
  pay alone suffices while the partner lists survivor annuities. At least one
  interval must still rely on that partner, even if later lists combine the
  two inputs.
- Python in the package (tests excluded): a string constant exactly equal to
  "military_retirement_pay". That covers source lists, `adds`, `add()` and
  direct entity reads. Longer variable names and comments are not that
  constant.

Allowed: the Python files in ALLOWED_PYTHON_FILES, which need the raw input
itself. The variable's own definition names it as a class, not a string, so it
needs no entry.

The check reads text and syntax trees without importing the model.
"""

import ast
import re
from pathlib import Path
from typing import NamedTuple

import yaml

PACKAGE = Path(__file__).resolve().parents[2]
PARAMETERS = PACKAGE / "parameters"
TESTS = PACKAGE / "tests"
RAW = "military_retirement_pay"
SURVIVORS = "military_retirement_pay_survivors"

ALLOWED_PYTHON_FILES = {
    "variables/gov/hhs/tanf/cash/income/_military_pension.py": (
        "adds both parts, because an entered total makes other people's total read zero"
    ),
    "variables/gov/states/de/dhss/tanf/income/unearned/de_tanf_gross_unearned_income.py": (
        "reads both parts of the total only where nobody entered the person's total, because another family's entry blanks it"
    ),
    "variables/gov/states/il/dhs/ccap/il_ccap_countable_military_retirement_pay.py": (
        "Illinois CCAP counts retired pay but exempts federal survivor benefits under 01.02.03(27)"
    ),
    # The total that benefit programs read.
    "variables/household/income/person/retirement/military_retirement_income.py": (
        "military_retirement_income adds the retiree pay and survivor annuities"
    ),
    # The armed forces part, which state tax rules read.
    "variables/household/income/person/retirement/armed_forces_retirement_pay.py": (
        "armed_forces_retirement_pay keeps the retiree's own armed forces pay"
    ),
    "variables/gov/states/pa/dhs/tanf/income/pa_tanf_gross_unearned_income.py": (
        "reads both parts of the total only where the total reads zero, because another family's entry blanks it"
    ),
    # Checks whether each part of the total is entered for last year.
    "variables/gov/states/va/dss/eap/va_eap_last_fall_known.py": (
        "prior-year income record check"
    ),
    # Wyoming LIEAP adds both parts of the total, each rounded to the cent.
    "variables/gov/states/wy/dfs/lieap/wy_lieap_countable_income.py": (
        "wy_lieap_countable_income adds the retiree pay and survivor annuities"
    ),
    # Checks whether a total leaves out an entry that it adds up.
    "variables/gov/usda/_ssi_entries_of_others.py": (
        "check of totals that somebody left blank"
    ),
}

# Illinois CCAP 01.02.03 item 27 exempts federal survivor benefits, so
# 01.02.02 item 5 counts military_retirement_pay alone.
IL_CCAP = "gov/states/il/dhs/ccap/income/countable_income/sources.yaml"
PROGRAM_PENSION_SOURCES = {
    IL_CCAP: "il_ccap_countable_military_retirement_pay",
    "gov/states/ms/dhs/ccpp/income/countable_income/unearned_sources.yaml": (
        "ms_ccpp_countable_military_retirement_income"
    ),
}

# A list that names the raw input because a partner list in the same concept
# holds the survivor annuities. Census money income sums 18 lists, and
# Appendix A counts a retiree's pay under pension or retirement income and a
# survivor's annuity under survivor benefits.
SPLIT_YAML_FILES = {
    "gov/household/census_money_income_sources/pension_or_retirement_income.yaml": (
        "gov/household/census_money_income_sources/survivor_benefits.yaml"
    ),
}


class PensionException(NamedTuple):
    dates: set[str]
    reason: str


PENSION_EXCEPTIONS = {
    "gov/local/ca/sbd/general_relief/income/sources/unearned.yaml": PensionException(
        {"2021-06-01"},
        "San Bernardino General Relief handbook unavailable and brochure silent on pensions",
    ),
    "gov/states/me/dhhs/tanf/income/sources/unearned.yaml": PensionException(
        {"2013-11-01"},
        "10-144 CMR Chapter 331, III.B (effective November 30, 2025) includes "
        "pensions and annuities but excludes income of children outside the "
        "assistance unit. Maine TANF omits SSI recipients and explicit "
        "exclusions from October 2019, subject to spouse deeming. Other "
        "nonmembers cannot always be identified.",
    ),
    # These programs count military retired pay, but their formulas sum the
    # whole SPM unit, so the total would also count income the rule excludes.
    "gov/states/nh/dhhs/ccap/income/countable_income/sources.yaml": PensionException(
        {"2024-01-01"},
        "New Hampshire He-C 6910.06(c)(1) excludes grandparents' income in "
        "three-generation households, which the formula counts",
    ),
    "gov/states/sc/dss/ccap/income/countable_income/sources.yaml": PensionException(
        {"2022-10-01"},
        "South Carolina's policy manual 2.1.8 counts an adult applicant apart from "
        "the applicant's parents, whose income the formula counts",
    ),
    "gov/states/tx/twc/ccs/income/sources.yaml": PensionException(
        {"2020-01-01"},
        "40 TAC 809.44(b)(10) excludes the income of children 14 to 19 in school, "
        "and 809.2 defines the family around parents; the formula counts both",
    ),
    # These programs count military retired pay too, but their formulas sum the whole
    # SPM unit, which can hold people the rule leaves out (#12675).
    "gov/states/az/hhs/ccap/income/countable_income/sources.yaml": PensionException(
        {"2025-10-01"},
        "Arizona CCAP R6-5-4914(C), (D) and (I)(1) limit the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/ak/dpa/ccap/income/countable_income/unearned_sources.yaml": PensionException(
        {"2022-01-01"},
        "Alaska CCAP manual 4070-4 A.1 limits the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/al/dhr/ccsp/income/countable_income/sources.yaml": PensionException(
        {"2024-01-01"},
        "Alabama CCSP's family definition excludes an independent grandparent's "
        "pension, which the formula counts",
    ),
    "gov/states/ct/oec/c4k/income/unearned_sources.yaml": PensionException(
        {"2020-01-01"},
        "Connecticut 17b-749-03 and 05 limit the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/ga/decal/caps/income/countable_income/sources.yaml": PensionException(
        {"2026-03-02"},
        "Georgia CAPS 5.4.3 limits multigenerational families, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/ia/hhs/cca/income/countable_income/unearned_sources.yaml": PensionException(
        {"2024-07-01"},
        "Iowa 441-170.2(1)(c) and (e) limit the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/la/ldoe/ccap/income/unearned_sources.yaml": PensionException(
        {"2022-02-01", "2025-04-20"},
        "Louisiana Bulletin 139 sections 103 and 509 limit the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/mt/dphhs/ccap/income/countable_income/sources.yaml": PensionException(
        {"2016-11-01"},
        "Montana ARM 37.80.202(6)-(8) limit the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/nc/ncdhhs/scca/income/sources.yaml": PensionException(
        {"2024-08-01"},
        "North Carolina SCCA chapter 7 III limits the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/nd/dhs/ccap/income/sources.yaml": PensionException(
        {"2024-07-01"},
        "North Dakota 400-28-35-05 limits the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/nj/njdhs/ccap/income/countable_income/unearned_sources.yaml": PensionException(
        {"2024-01-01"},
        "New Jersey NJAC 10:15-9.2(a)1 and 3 limit the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/ok/dhs/ccs/income/sources.yaml": PensionException(
        {"2023-01-01"},
        "Oklahoma OAC 340:40-7-6(b) limits the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/sd/dss/cca/income/sources.yaml": PensionException(
        {"2026-08-01"},
        "South Dakota CCA manual 6.2 and 8.3.5 limit the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/va/dss/ccsp/income/countable_income/unearned_sources.yaml": PensionException(
        {"2023-01-01"},
        "Virginia CCSP guidance 3.4 C-E limits the family, excluding an independent "
        "grandparent's pension, which the formula counts",
    ),
    "gov/states/wi/dcf/shares/income/sources.yaml": PensionException(
        {"2025-10-01"},
        "Wisconsin Shares handbook 4.1 and 6.1 limit the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/wy/dfs/ccap/income/countable_income/sources.yaml": PensionException(
        {"2024-04-01"},
        "Wyoming child care chapter 1 8(e)(iii)-(iv) limit the family, excluding an "
        "independent grandparent's pension, which the formula counts",
    ),
    "gov/states/ca/cdss/child_care/income/sources.yaml": PensionException(
        {"2000-01-01"},
        "California WIC 10271.5(d) and 10290(f) exclude an SSI/SSP recipient's "
        "income, which the formula counts",
    ),
    "gov/states/ut/dwf/ccap/income/sources/unearned.yaml": PensionException(
        {"2020-01-01"},
        "Utah DWS 240-1D treats related adults without a child in common as separate "
        "households; the formula counts both",
    ),
    "gov/states/co/cdhs/tanf/income/unearned.yaml": PensionException(
        {"2010-01-01"},
        "Colorado Works 3.605.4.B.27 excludes an SSI recipient's income, which the "
        "formula counts",
    ),
    "gov/states/ma/dta/tcap/gross_income/unearned.yaml": PensionException(
        {"2000-01-01"},
        "Massachusetts 106 CMR 704.250(A)(1) excludes an SSI recipient's income, "
        "which the formula counts",
    ),
    "gov/states/mn/dcyf/mfip/income/sources/unearned.yaml": PensionException(
        {"2010-07-01"},
        "Minnesota MFIP CM 0016.15 excludes an SSI recipient's income, which the "
        "formula counts",
    ),
    "gov/states/nd/dhs/tanf/income/sources/unearned.yaml": PensionException(
        {"2010-07-01"},
        "North Dakota 400-19-105-40-15 excludes an SSI recipient's income, which the "
        "formula counts",
    ),
    "gov/states/wy/dfs/power/income/sources/unearned.yaml": PensionException(
        {"2010-07-01"},
        "Wyoming POWER manual 507.C and 901 exclude an SSI recipient's income, which "
        "the formula counts",
    ),
    "gov/hhs/tanf/cash/income/sources/unearned.yaml": PensionException(
        {"2010-07-01"},
        "Virginia TANF reads this default, and its chapter 300 305.4 excludes an SSI "
        "recipient's income, which the formula counts",
    ),
    "gov/states/nc/ncdhhs/tanf/income/unearned.yaml": PensionException(
        {"1997-01-01"},
        "The list before February 2017 stays unchanged because the text of "
        "the rule for those years has not been reviewed",
    ),
    "gov/states/sc/tanf/income/unearned/sources.yaml": PensionException(
        {"1996-07-01"},
        "South Carolina TANF 7.5 counts a caretaker's income only when the "
        "caretaker's needs are included; the formula always counts it",
    ),
    "gov/states/dc/dhs/tanf/income/sources/unearned.yaml": PensionException(
        {"2001-01-01"},
        "DC Code 4-205.15 and 4-205.22(b)(1) count another adult's resources only as "
        "actual support; the formula counts all of a grandparent's pension",
    ),
    "gov/local/ca/marin/general_relief/income_sources.yaml": PensionException(
        {"2025-07-01"},
        "Marin General Relief 4.6.3 evaluates unmarried cohabitants separately; the "
        "formula sums both",
    ),
    "gov/usda/wic/income/sources.yaml": PensionException(
        {"2009-01-01"},
        "WIC allows separate economic units in one dwelling (Texas CS:10.0); the "
        "formula sums the SPM unit",
    ),
    "gov/states/tx/dta/csfp/income/sources.yaml": PensionException(
        {"2009-01-01"},
        "Texas CSFP handbook 3 requires a common economic unit; the formula sums the "
        "SPM unit",
    ),
    # These programs count pensions, but their formulas sum the whole SPM unit,
    # which can hold someone whose income the rule leaves out (#12675).
    "gov/hhs/head_start/income/sources.yaml": PensionException(
        {"2021-01-01"},
        "45 CFR 1305.2 defines the family by support, relationship and caregiving, "
        "excluding a self-supporting grandparent's pension, which the formula counts "
        "unless parent IDs link the grandparent, they file separately, their "
        "income is above their own guideline, every minor names a resident parent, "
        "and neither the grandparent nor anyone on their return is a minor, "
        "a minor's parent, a possible parent or a named guardian",
    ),
    "gov/hud/annual_income/sources/unearned.yaml": PensionException(
        {"2024-01-01"},
        "24 CFR 5.609(b)(8) excludes a live-in aide's income, which the formula counts",
    ),
    "gov/states/ca/calepa/carb/cvrp/income/sources.yaml": PensionException(
        {"2009-01-01"},
        "The CVRP Implementation Manual counts members 18 or older, excluding a "
        "minor's Survivor Benefit Plan annuity, which the formula counts",
    ),
    "gov/states/il/isbe/income/countable_sources.yaml": PensionException(
        {"2015-01-01"},
        "The ISBE Preschool for All manual counts parents' and guardians' income, "
        "excluding a grandparent's pension, which the formula counts",
    ),
    "gov/local/ca/oc/general_relief/income/sources/unearned.yaml": PensionException(
        {"2024-11-01"},
        "Orange County General Relief 20.4(a) makes separate cases by economic unit, "
        "excluding a separate sibling's pension, which the formula counts",
    ),
    "gov/local/ca/scc/general_assistance/countable_income/unearned_sources.yaml": PensionException(
        {"2016-04-01"},
        "Santa Clara GA 160, 200 and 201 count responsible relatives' and available "
        "income, excluding an independent sibling's pension, which the formula counts",
    ),
    "gov/local/ca/sf/caap/countable_income/sources/unearned.yaml": PensionException(
        {"2017-01-01"},
        "San Francisco CAAP manual 99.3-1 builds the family around the applicant, a "
        "spouse or partner and minor children, excluding an adult sibling's pension, "
        "which the formula counts",
    ),
    "gov/local/ca/riv/cap/liheap/countable_income/sources.yaml": PensionException(
        {"2024-01-01"},
        "California's LIHEAP state plan excludes a qualifying live-in aide's income, "
        "which the formula counts",
    ),
    "gov/states/tx/tdhca/ceap/income/sources.yaml": PensionException(
        {"2023-10-01"},
        "From 2024, tx_ceap_countable_income_person adds military_retirement_income "
        "from other_pension_sources.yaml in homes with one tax return. Homes with "
        "more returns keep sources.yaml alone because 42 U.S.C. 8622(5) defines "
        "the household as one economic unit buying energy in common, excluding "
        "a separately renting sibling's pension.",
    ),
    "gov/states/tx/fpp/income/sources/unearned.yaml": PensionException(
        {"2016-07-01"},
        "Texas FPP Policy Manual 4140 Step 2 counts an adult applicant's, a "
        "spouse's and children's income, excluding a co-resident parent's "
        "pension, which the formula counts",
    ),
    "gov/usda/csfp/income/sources.yaml": PensionException(
        {"2009-01-01"},
        "7 CFR 250.2 makes someone who buys and prepares food apart a separate "
        "household, excluding a separately purchasing sibling's pension, which "
        "the formula counts",
    ),
}


def list_entry_pattern(name: str) -> re.Pattern:
    """A block list entry (`- name`) or a flow list entry (`[a, name]`)."""
    return re.compile(r"(?:^\s*-\s*|[\[,]\s*)" + name + r"\s*(?:$|[\],])")


YAML_RAW_ENTRY = list_entry_pattern(RAW)
YAML_SURVIVORS_ENTRY = list_entry_pattern(SURVIVORS)


def is_tax_side(relative: Path) -> bool:
    """Whether a path under the package or parameter tree is a tax rule."""
    parts = relative.parts
    under_irs = any(parts[i : i + 2] == ("gov", "irs") for i in range(len(parts)))
    return under_irs or "tax" in parts[:-1]


def raw_yaml_lines(text: str) -> list[int]:
    """Uncommented raw entries in YAML text that lists no survivor annuities."""
    raw_lines = []
    lists_survivors = False
    for number, line in enumerate(text.splitlines(), start=1):
        code = line.split("#", 1)[0]
        if YAML_RAW_ENTRY.search(code):
            raw_lines.append(number)
        if YAML_SURVIVORS_ENTRY.search(code):
            lists_survivors = True
    return [] if lists_survivors else raw_lines


def dated_lists(text: str) -> dict[str, list]:
    """Each dated list in a parameter file, keyed by its date string."""
    # Keep dates as strings, including 0000-01-01. Parse comments and both
    # block and flow lists without importing the model.
    parameter = yaml.load(text, Loader=yaml.BaseLoader)
    if not isinstance(parameter, dict) or not isinstance(parameter.get("values"), dict):
        return {}
    lists = {}
    for date, sources in parameter["values"].items():
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            continue
        if isinstance(sources, dict):
            sources = sources.get("value")
        if isinstance(sources, list):
            lists[date] = sources
    return lists


def pension_coverage(text: str, partner_text: str = "") -> dict[str, str]:
    """Classify each pension interval as combined, split or missing."""
    if "pension_income" not in text:
        return {}
    pension_lists = dated_lists(text)
    partner_lists = dated_lists(partner_text) if partner_text else {}
    coverage = {}
    sources = []
    partner_sources = []
    # ISO dates sort chronologically, including 0000-01-01. Carry each list
    # forward when only the other one changes.
    for date in sorted(pension_lists.keys() | partner_lists.keys()):
        sources = pension_lists.get(date, sources)
        partner_sources = partner_lists.get(date, partner_sources)
        if "pension_income" not in sources and "taxable_pension_income" not in sources:
            continue
        if "military_retirement_income" in sources or (
            RAW in sources and SURVIVORS in sources
        ):
            coverage[date] = "combined"
        elif RAW in sources and SURVIVORS in partner_sources:
            coverage[date] = "split"
        else:
            coverage[date] = "missing"
    return coverage


def missing_military_retirement_dates(text: str, partner_text: str = "") -> list[str]:
    """Start dates of pension intervals missing either military component."""
    coverage = pension_coverage(text, partner_text)
    return [date for date, status in coverage.items() if status == "missing"]


def needs_partner(text: str, partner_text: str) -> bool:
    """Whether any pension interval relies on its partner for annuities."""
    return "split" in pension_coverage(text, partner_text).values()


def raw_python_lines(source: str, filename: str = "<string>") -> list[int]:
    """Line numbers of string constants equal to the raw input name."""
    tree = ast.parse(source, filename=filename)
    return sorted(
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and node.value == RAW
    )


def package_python_files():
    for path in sorted(PACKAGE.rglob("*.py")):
        if TESTS in path.parents:
            continue
        yield path


def test_detectors_flag_raw_readers_and_skip_everything_else():
    assert raw_yaml_lines(
        "values:\n"
        "  2025-01-01:\n"
        "    - pension_income\n"
        "    - military_retirement_pay\n"
        "    - military_retirement_pay  # trailing comment\n"
        "  2026-01-01: [pension_income, military_retirement_pay]\n"
    ) == [4, 5, 6]
    assert (
        raw_yaml_lines(
            "values:\n"
            "  2025-01-01:\n"
            "    - military_retirement_income\n"
            "    # - military_retirement_pay\n"
            "    # military_retirement_pay is a separate input\n"
            "  2026-01-01: [pension_income, military_retirement_income]\n"
        )
        == []
    )
    assert (
        raw_yaml_lines(
            "values:\n"
            "  2025-01-01:\n"
            "    - military_retirement_pay\n"
            "    - military_retirement_pay_survivors\n"
        )
        == []
    )
    assert raw_yaml_lines(
        "values:\n"
        "  2025-01-01:\n"
        "    - military_retirement_pay\n"
        "    # - military_retirement_pay_survivors\n"
    ) == [3]
    assert raw_python_lines(
        'sources.append("military_retirement_pay")\n'
        'adds = ["pension_income", "military_retirement_pay"]\n'
        'pay = person("military_retirement_pay", period)\n'
    ) == [1, 2, 3]
    assert (
        raw_python_lines(
            "class military_retirement_pay(Variable):\n"
            '    label = "Military retirement pay"\n'
            "# military_retirement_pay in a comment\n"
            'pay = person("military_retirement_income", period)\n'
            'pay = person("military_retirement_pay_survivors", period)\n'
        )
        == []
    )
    assert is_tax_side(Path("gov/irs/gross_income/sources.yaml"))
    assert is_tax_side(Path("gov/states/mo/tax/income/subtractions/x.yaml"))
    assert is_tax_side(Path("variables/gov/states/vt/tax/income/x.py"))
    assert not is_tax_side(Path("gov/states/tx/tanf/income/sources/unearned.yaml"))
    assert not is_tax_side(Path("gov/states/ga/dfcs/liheap/income/tax.yaml"))


def test_benefit_source_lists_do_not_read_raw_military_retirement_pay():
    violations = []
    for path in sorted(PARAMETERS.rglob("*.yaml")):
        relative = path.relative_to(PARAMETERS)
        if is_tax_side(relative):
            continue
        text = path.read_text(encoding="utf-8")
        if RAW not in text:
            continue
        # This check scans whole files. The pension guard below checks the
        # lists in effect whenever either file changes.
        partner = SPLIT_YAML_FILES.get(relative.as_posix())
        if partner is not None:
            text += "\n" + (PARAMETERS / partner).read_text(encoding="utf-8")
        for line in raw_yaml_lines(text):
            violations.append(f"{path.relative_to(PACKAGE).as_posix()}:{line}")
    assert not violations, (
        "List military_retirement_income, not the retiree-only "
        "military_retirement_pay input, so military Survivor Benefit Plan "
        "annuities count. Raw entries:\n" + "\n".join(violations)
    )


def test_benefit_python_does_not_read_raw_military_retirement_pay():
    violations = []
    for path in package_python_files():
        relative = path.relative_to(PACKAGE)
        if relative.as_posix() in ALLOWED_PYTHON_FILES or is_tax_side(relative):
            continue
        source = path.read_text(encoding="utf-8")
        if RAW not in source:
            continue
        for line in raw_python_lines(source, filename=str(path)):
            violations.append(f"{relative.as_posix()}:{line}")
    assert not violations, (
        "Read or add military_retirement_income, not the retiree-only "
        "military_retirement_pay input, so military Survivor Benefit Plan "
        "annuities count. If a reader truly needs the retiree's pay alone, "
        "add its file to ALLOWED_PYTHON_FILES with the reason. Raw reads:\n"
        + "\n".join(violations)
    )


def test_split_yaml_files_still_need_their_partner():
    needless = [
        relative
        for relative, partner in SPLIT_YAML_FILES.items()
        if not (PARAMETERS / relative).exists()
        or not needs_partner(
            (PARAMETERS / relative).read_text(encoding="utf-8"),
            (PARAMETERS / partner).read_text(encoding="utf-8"),
        )
    ]
    assert not needless, (
        "No pension interval needs these SPLIT_YAML_FILES entries for "
        "survivor annuities. Remove them:\n" + "\n".join(needless)
    )


def test_allowed_python_files_still_read_the_raw_input():
    stale = [
        relative
        for relative in ALLOWED_PYTHON_FILES
        if not (PACKAGE / relative).exists()
        or not raw_python_lines((PACKAGE / relative).read_text(encoding="utf-8"))
    ]
    assert not stale, (
        "These ALLOWED_PYTHON_FILES entries no longer read the raw "
        "military_retirement_pay input; remove them:\n" + "\n".join(stale)
    )


def test_pension_detector_checks_each_dated_list():
    assert missing_military_retirement_dates(
        "values:\n"
        "  0000-01-01:\n"
        "  - pension_income  # military_retirement_income\n"
        "  # - military_retirement_income\n"
        "  2023-01-01: [pension_income, military_retirement_income]\n"
        "  2024-01-01: [taxable_pension_income, tax_exempt_pension_income]\n"
        "  2025-01-01: [pension_income, military_retirement_pay]\n"
        "  2026-01-01: [pension_income, military_retirement_pay_survivors]\n"
        "  2027-01-01: [pension_income, military_retirement_pay, military_retirement_pay_survivors]\n"
        "  2028-01-01: [retirement_distributions, tax_exempt_pension_income]\n"
    ) == ["0000-01-01", "2024-01-01", "2025-01-01", "2026-01-01"]
    # A split list passes only on dates its partner holds the survivor annuities.
    assert missing_military_retirement_dates(
        "values:\n"
        "  2020-01-01: [pension_income, military_retirement_pay]\n"
        "  2024-01-01: [pension_income, military_retirement_pay]\n"
        "  2026-01-01: [pension_income, military_retirement_pay]\n",
        "values:\n"
        "  2022-01-01: [survivor_benefits, military_retirement_pay_survivors]\n"
        "  2025-01-01: [survivor_benefits]\n",
    ) == ["2020-01-01", "2025-01-01", "2026-01-01"]


def test_pension_detector_catches_partner_only_change():
    assert missing_military_retirement_dates(
        "values:\n  0000-01-01: [pension_income, military_retirement_pay]\n",
        "values:\n"
        "  0000-01-01: [survivor_benefits, military_retirement_pay_survivors]\n"
        "  2027-01-01: [survivor_benefits]\n",
    ) == ["2027-01-01"]


def test_split_detector_keeps_partner_for_earlier_interval():
    pension = (
        "values:\n"
        "  0000-01-01: [pension_income, military_retirement_pay]\n"
        "  2027-01-01: [pension_income, military_retirement_pay, military_retirement_pay_survivors]\n"
    )
    partner = (
        "values:\n"
        "  0000-01-01: [survivor_benefits, military_retirement_pay_survivors]\n"
        "  2027-01-01: [survivor_benefits]\n"
    )
    assert missing_military_retirement_dates(pension, partner) == []
    assert needs_partner(pension, partner)


def test_split_detector_rejects_partner_when_always_combined():
    assert not needs_partner(
        "values:\n"
        "  0000-01-01: [pension_income, military_retirement_pay, military_retirement_pay_survivors]\n"
        "  2027-01-01: [pension_income, military_retirement_income]\n",
        "values:\n  0000-01-01: [survivor_benefits]\n",
    )


def pension_list_violations(
    parameters: Path, exceptions: dict[str, PensionException]
) -> list[str]:
    """Report each difference between uncovered and documented blocks."""
    missing = set()
    for path in parameters.rglob("*.yaml"):
        relative = path.relative_to(parameters)
        if is_tax_side(relative):
            continue
        partner = SPLIT_YAML_FILES.get(relative.as_posix())
        partner_text = (
            (parameters / partner).read_text(encoding="utf-8") if partner else ""
        )
        text = path.read_text(encoding="utf-8")
        required = PROGRAM_PENSION_SOURCES.get(relative.as_posix())
        lists = dated_lists(text) if required else {}
        for date in missing_military_retirement_dates(text, partner_text):
            if required and required in lists.get(date, []):
                continue
            missing.add((relative.as_posix(), date))

    documented = {
        (relative, date)
        for relative, exception in exceptions.items()
        for date in exception.dates
    }
    return [
        f"{relative} ({date}): missing military retirement income"
        for relative, date in sorted(missing - documented)
    ] + [
        f"{relative} ({date}): stale pension exception"
        for relative, date in sorted(documented - missing)
    ]


def test_pension_detector_flags_new_gap_in_excepted_file(tmp_path):
    (tmp_path / "income.yaml").write_text(
        "values:\n  2020-01-01: [pension_income]\n  2027-01-01: [pension_income]\n",
        encoding="utf-8",
    )
    exceptions = {"income.yaml": PensionException({"2020-01-01"}, "Existing gap")}
    assert pension_list_violations(tmp_path, exceptions) == [
        "income.yaml (2027-01-01): missing military retirement income"
    ]


def test_pension_detector_flags_one_stale_date_in_excepted_file(tmp_path):
    (tmp_path / "income.yaml").write_text(
        "values:\n"
        "  2020-01-01: [pension_income]\n"
        "  2027-01-01: [pension_income, military_retirement_income]\n",
        encoding="utf-8",
    )
    exceptions = {
        "income.yaml": PensionException({"2020-01-01", "2027-01-01"}, "Two gaps")
    }
    assert pension_list_violations(tmp_path, exceptions) == [
        "income.yaml (2027-01-01): stale pension exception"
    ]


def test_benefit_pension_lists_count_military_retirement():
    violations = pension_list_violations(PARAMETERS, PENSION_EXCEPTIONS)
    assert not violations, (
        "Add military_retirement_income to uncovered pension lists or document "
        "the path, dates and reason in PENSION_EXCEPTIONS. Remove stale dates.\n"
        + "\n".join(violations)
    )
