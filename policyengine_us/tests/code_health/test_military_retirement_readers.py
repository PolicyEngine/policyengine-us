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
  its policy is documented in PENSION_EXCEPTIONS. A list SPLIT_YAML_FILES names
  may hold the retiree's pay alone while its partner's list in effect on the
  same date holds the survivor annuities.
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

import yaml

PACKAGE = Path(__file__).resolve().parents[2]
PARAMETERS = PACKAGE / "parameters"
TESTS = PACKAGE / "tests"
RAW = "military_retirement_pay"
SURVIVORS = "military_retirement_pay_survivors"

ALLOWED_PYTHON_FILES = {
    # The total that benefit programs read.
    "variables/household/income/person/retirement/military_retirement_income.py": (
        "military_retirement_income adds the retiree pay and survivor annuities"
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


PENSION_EXCEPTIONS = {
    "gov/local/ca/sbd/general_relief/income/sources/unearned.yaml": (
        "San Bernardino General Relief handbook unavailable and brochure silent on pensions"
    ),
    "gov/states/me/dhhs/tanf/income/sources/unearned.yaml": (
        "Maine TANF manual unavailable and 22 MRS 3762 does not specify pensions"
    ),
    # These programs count military retired pay, but their formulas sum the
    # whole SPM unit, so the total would also count income the rule excludes.
    "gov/states/il/dhs/ccap/income/countable_income/sources.yaml": (
        "Illinois CCAP 01.02.03 item 27 exempts federal survivor benefits, which "
        "military_retirement_income includes"
    ),
    "gov/states/ms/dhs/ccpp/income/countable_income/unearned_sources.yaml": (
        "Mississippi CCPP Rule 5.4 counts parents' and responsible adults' receipts, "
        "and the formula would count a child's own Survivor Benefit Plan annuity"
    ),
    "gov/states/nh/dhhs/ccap/income/countable_income/sources.yaml": (
        "New Hampshire He-C 6910.06(c)(1) excludes grandparents' income in "
        "three-generation households, which the formula counts"
    ),
    "gov/states/sc/dss/ccap/income/countable_income/sources.yaml": (
        "South Carolina's policy manual 2.1.8 counts an adult applicant apart from "
        "the applicant's parents, whose income the formula counts"
    ),
    "gov/states/tx/twc/ccs/income/sources.yaml": (
        "40 TAC 809.44(b)(10) excludes the income of children 14 to 19 in school, "
        "and 809.2 defines the family around parents; the formula counts both"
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


def missing_military_retirement_dates(text: str, partner_text: str = "") -> list[str]:
    """Dated pension lists missing the military total or one of its inputs.

    With a partner list's text, a date also passes when it lists the retiree's
    pay and the partner's list in effect on that date lists the survivor
    annuities.
    """
    if "pension_income" not in text:
        return []
    partner_lists = dated_lists(partner_text) if partner_text else {}
    missing = []
    for date, sources in dated_lists(text).items():
        if "pension_income" not in sources and "taxable_pension_income" not in sources:
            continue
        if "military_retirement_income" in sources or (
            RAW in sources and SURVIVORS in sources
        ):
            continue
        # ISO date strings sort in date order.
        in_effect = [start for start in partner_lists if start <= date]
        partner_sources = partner_lists[max(in_effect)] if in_effect else []
        if RAW in sources and SURVIVORS in partner_sources:
            continue
        missing.append(date)
    return missing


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
        # The list passes while its partner's file names the annuities. This
        # guard reads each file's text; test_income_concept_parity checks that
        # every year counts them.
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
        for relative in SPLIT_YAML_FILES
        if not (PARAMETERS / relative).exists()
        or not raw_yaml_lines((PARAMETERS / relative).read_text(encoding="utf-8"))
    ]
    assert not needless, (
        "These SPLIT_YAML_FILES entries no longer list the raw input without "
        "the survivor annuities; remove them:\n" + "\n".join(needless)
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
    ) == ["2020-01-01", "2026-01-01"]


def test_benefit_pension_lists_count_military_retirement():
    violations = []
    for path in sorted(PARAMETERS.rglob("*.yaml")):
        relative = path.relative_to(PARAMETERS)
        if is_tax_side(relative) or relative.as_posix() in PENSION_EXCEPTIONS:
            continue
        partner = SPLIT_YAML_FILES.get(relative.as_posix())
        partner_text = (
            (PARAMETERS / partner).read_text(encoding="utf-8") if partner else ""
        )
        for date in missing_military_retirement_dates(
            path.read_text(encoding="utf-8"), partner_text
        ):
            violations.append(f"{path.relative_to(PACKAGE).as_posix()} ({date})")
    assert not violations, (
        "Add military_retirement_income after the pension entry in each "
        "dated list below so both retired pay and survivor annuities count. "
        "If the rule excludes military retirement, is unclear, or the list "
        "is not income, add its parameter path and reason to PENSION_EXCEPTIONS.\n"
        + "\n".join(violations)
    )


def test_pension_exceptions_still_need_an_exception():
    stale = [
        relative
        for relative in PENSION_EXCEPTIONS
        if is_tax_side(Path(relative))
        or not (PARAMETERS / relative).exists()
        or not missing_military_retirement_dates(
            (PARAMETERS / relative).read_text(encoding="utf-8")
        )
    ]
    assert not stale, (
        "These PENSION_EXCEPTIONS entries no longer have a benefit pension "
        "list missing military retirement income. Remove them:\n" + "\n".join(stale)
    )
