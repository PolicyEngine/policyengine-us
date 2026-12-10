"""Invariants for every state unemployment insurance model.

Independent reviews of the state unemployment insurance (UI) models found the
same defects in more than one state. Each test below checks one invariant over
every state program it finds, so a state added later is covered without edits.
Every scenario starts from the program's own YAML fixture (see Fixtures) and
changes only input variables, apart from two overrides of computed variables,
each in its own Simulation: the gate test forces monetary eligibility off and
the cap test lifts the maximum benefit amount.

1. Eligibility gate. Each benefit variable is defined_for its state's monetary
   eligibility variable, unless ALTERNATIVE_GATES names it with the reason its
   formula gates another way, and forcing eligibility off leaves no benefit.
2. No wages. With every wage input, quarter count and qualifying wage, hours
   or weeks input at zero, every program pays nothing.
3. Contradictory wage inputs. This is a contract on how the model handles
   inputs no claimant can have, not a statutory rule: with zero wages in every
   quarter but positive base-period wages, the model pays nothing. The test
   zeroes every quarter-wage input, and base-period hours where HOURS_ROUTES
   names an hours route that needs no high-quarter wages; it keeps base-period
   wages, quarter counts and other hours as the fixture sets them. A second
   case raises total base-period wages while holding supplied taxable wages at
   the fixture's values. A base period can span two calendar years, so its
   aggregate taxable wages can exceed one year's taxable wage base. The test
   checks for zero payment, not ineligibility: the
   Missouri and Utah models can stay eligible but pay nothing.
   KNOWN_HIGH_QUARTER_DEFECTS lists the cases that still pay, with the reason.
   Those cases raise KnownPositivePayment and are strict expected failures, so
   fixing one fails the test until its entry is removed, and any other failure
   in them is reported as a failure.
4. Partial earnings. With no dependents, so no dependency allowance, neither
   the annual benefit nor the weekly payable amount is ever negative or
   non-finite, or rises as weekly earnings rise. Earnings run in steps of 1%
   of the weekly benefit amount up to three times it, a cent either side of
   it, five times it, and fixed amounts with fractional cents. Zero earnings
   must pay, both amounts must be zero at the highest earnings, and some
   earnings must pay strictly between nothing and the zero-earnings payment.
   That last check uses the weekly amount where the program has one, because
   a claim that reaches its dollar cap keeps the annual benefit flat while
   the weekly amount moves. New York's weekly payable amount must also equal
   its weekly benefit rate less earnings above the partial benefit credit,
   and never less than zero; the credit is the greater of half that rate and
   $100, rounded up to a whole dollar (Labor Law §§ 525 and 590(5)(c)). The
   model still applies hours tiers, so New York raises
   KnownNewYorkEarningsDefect, a strict expected failure until the model is
   rebuilt. The invariant needs no dependents: the Maine and Massachusetts
   models pay a dependency allowance for each week paid until the regular
   balance runs out, so with dependents a reduced weekly payment can stretch
   the balance over more weeks and raise the annual total.
5. Hours worked. Where a program has a weekly-hours input, the weekly payable
   amount is never negative or non-finite, never rises with hours, is
   positive at zero hours and zero at 168 hours. New York is left out:
   NYSDOL no longer bases partial benefits on hours worked, so the test does
   not treat its model's hours tiers as correct.
6. Dollar cap. With zero weekly earnings, no dependents and 52 weeks claimed,
   the claimant is eligible, the maximum benefit amount is positive, the annual
   benefit with that amount lifted exceeds it, and the annual benefit equals it
   within a cent, or within the shortfall CAP_ROUNDING allows for a program
   that rounds the annual benefit down. CAP_CLAIMS replaces a fixture's wages
   where its claim would reach the duration limit before the dollar cap.
   DURATION_DEFINED_CAPS names programs whose maximum is the duration times the
   weekly benefit amount, so only the upper bound is checked. A 52-week claim
   with the fixture's own wages and earnings, and no dependents, must also stay
   within the maximum. New York and New Jersey have no maximum benefit amount
   variable. PARTIAL_CAP_CLAIMS lists partial claims whose reduced weekly
   payments continue past the duration that sets the maximum; each must reach
   the maximum, and exceed it with the maximum lifted.
7. Claim length. With zero weekly earnings, zero weeks claimed pays nothing
   and 52 weeks pays something.

Programs. A program lives in a directory named unemployment_insurance or
unemployment_compensation under gov/states/<st>/<agency>/. Each variable
<prefix> there that starts with <st>_ and has a <prefix>_monetarily_eligible
(or else <prefix>_eligible) variable beside it is a program. Its inputs are
the variables <prefix><suffix> for the suffixes below, so older programs
(pa_uc, nj_unemployment_insurance) are covered too; weeks claimed fall back to
the shared weeks_unemployed. A test runs only for the programs that have its
input. Every id in KNOWN_PROGRAMS must be found. PROGRAMS_WITHOUT lists the
programs that lack each common input, and PROGRAMS_WITH the programs that
have each rare input or a dependency allowance, so a variable under a new
name fails a test instead of dropping a program silently. Every wage,
earnings, hours, weeks, claim or dependents input a test changes must be a
Person, YEAR variable without a formula.

Fixtures. Each program's eligible claimant comes from its own YAML tests. A
case qualifies if it expects a positive benefit, sets no variable its program
computes and describes one person. Among those, the test prefers a case that
sets high-quarter wages, then a flat input mapping over a one-person
people/households structure, then the latest period, then file order (the
benefit's own file, then integration.yaml, then the rest). FIXTURE_OVERRIDES
names a case instead, with the reason. The discovery code reads files with
os, re and yaml only, so a script can run it without the model to print each
state's fixture.

Cost. Each scenario runs as one Simulation of isolated one-person
households, one per earnings, hours, weeks or claim row: about 430
simulations. On 2026-12-10, with two pytest-xdist workers on a loaded laptop,
the file used about a minute of CPU time, pytest reported 90 to 185 seconds,
and the largest process peaked at 1.0 to 1.2 GB resident.
"""

import math
import os
import re

import pytest
import yaml

from policyengine_us import Simulation

# --- Discovery: os, re and yaml only ---

PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VARIABLES = os.path.join(PACKAGE, "variables", "gov", "states")
YAML_TESTS = os.path.join(PACKAGE, "tests", "policy", "baseline", "gov", "states")
PROGRAM_DIRECTORIES = ("unemployment_insurance", "unemployment_compensation")
ELIGIBILITY_SUFFIXES = ("_monetarily_eligible", "_eligible")
HIGH_QUARTER_SUFFIXES = (
    "_high_quarter_wages",
    "_highest_quarter_wages",
    "_high_quarter_total_wages",
    "_high_quarter_taxable_wages",
)
# Wages of quarters other than the high quarter, which are zero when the high
# quarter's are.
OTHER_QUARTER_SUFFIXES = (
    "_second_high_quarter_wages",
    "_third_high_quarter_wages",
    "_highest_consecutive_two_quarter_wages",
    "_last_two_quarters_wages",
)
BASE_PERIOD_SUFFIXES = (
    "_base_period_wages",
    "_base_year_wages",
    "_base_period_total_wages",
    "_base_period_taxable_wages",
)
# Base-period inputs of taxable wages. The high-wage mutation raises total wages
# while holding these supplied values fixed.
TAXABLE_MARKER = "_taxable_"
BASE_PERIOD_HOURS_SUFFIXES = ("_base_period_hours",)
WEEKLY_EARNINGS_SUFFIXES = (
    "_gross_weekly_earnings",
    "_weekly_gross_wages",
    "_weekly_earnings",
)
WEEKLY_PAYABLE_SUFFIXES = (
    "_weekly_payable",
    "_weekly_payable_amount",
    "_partial_weekly_benefit",
)
WEEKLY_BENEFIT_SUFFIXES = (
    "_weekly_benefit_amount",
    "_weekly_benefit_rate",
    "_weekly_benefit",
)
WEEKLY_HOURS_SUFFIXES = ("_weekly_hours_worked",)
ALLOWANCE_SUFFIXES = ("_dependent_allowance", "_dependency_allowance")
WEEKS_SUFFIXES = ("_weeks_unemployed", "_weeks_claimed")
SHARED_WEEKS = "weeks_unemployed"
GROUPS = ("tax_units", "spm_units", "households", "families", "marital_units")
CASE_KEYS = {"name", "period", "absolute_error_margin", "input", "output"}
FORMULA_MARKERS = ("def formula", "adds =", "subtracts =")
BOOL_PATTERN = re.compile(r"^\s*value_type\s*=\s*bool\b", re.MULTILINE)
YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

# Cases chosen by name instead of by rank, with the reason.
FIXTURE_OVERRIDES = {
    "in_ui": dict(
        file="tests/policy/baseline/gov/states/in/dwd/unemployment_insurance/integration.yaml",
        case="Indiana claimant receives partial benefits from part-time earnings",
        reason=(
            "The ranked case's $37 WBA is below the $100 earnings disregard, so "
            "no earnings reduce its payment; this case's $200 WBA can be reduced."
        ),
    ),
    "md_ui": dict(
        file="tests/policy/baseline/gov/states/md/labor/unemployment_insurance/integration.yaml",
        case="Fully unemployed maximum-rate claimant exhausts the benefit account",
        reason=(
            "The ranked case's $50 WBA equals the $50 earnings disregard, so no "
            "earnings reduce its payment; this case's $430 WBA can be reduced."
        ),
    ),
}


def variable_sources(directory):
    """{variable name: source} for the variable files under a directory."""
    sources = {}
    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith(".py") and file != "__init__.py":
                with open(os.path.join(root, file)) as source:
                    sources[file[:-3]] = source.read()
    return sources


def benefits_and_eligibility(state, names):
    """Every (benefit, eligibility) pair among a directory's variables."""
    pairs = {}
    for suffix in ELIGIBILITY_SUFFIXES:
        for name in sorted(names):
            prefix = name[: -len(suffix)]
            if (
                name.endswith(suffix)
                and prefix in names
                and prefix.startswith(state + "_")
            ):
                pairs.setdefault(prefix, name)
    return sorted(pairs.items())


def yaml_files(directory, benefit):
    """The directory's YAML files, the benefit's own and integration first."""
    paths = []
    for root, _, files in os.walk(directory):
        paths += [os.path.join(root, f) for f in files if f.endswith(".yaml")]
    first = {benefit + ".yaml": 0, "integration.yaml": 1}
    return sorted(paths, key=lambda path: (first.get(os.path.basename(path), 2), path))


def one_person(inputs):
    """(flat inputs, person or None) for a one-person case, or None."""
    if not any(key in inputs for key in ("people", *GROUPS)):
        return dict(inputs), None
    people = inputs.get("people") or {}
    if set(inputs) - {"people", *GROUPS} or len(people) != 1:
        return None
    person, values = next(iter(people.items()))
    flat = dict(values or {})
    for group in GROUPS:
        instances = inputs.get(group) or {}
        if len(instances) > 1:
            return None
        for values in instances.values():
            values = dict(values or {})
            if list(values.pop("members", [person])) != [person]:
                return None
            flat.update(values)
    return flat, person


def expected_benefit(output, benefit, year):
    """A one-person case's expected benefit, given flat or under people."""
    people = output.get("people") or {}
    if benefit not in output and len(people) == 1:
        output = next(iter(people.values())) or {}
    value = output.get(benefit)
    if isinstance(value, dict):
        value = value.get(year, value.get(str(year)))
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def find_fixture(benefit, directory, computed, high_quarter, override):
    """(fixture, None) for the program's eligible case, or (None, reason)."""
    if not os.path.isdir(directory):
        return None, f"no YAML tests in {os.path.relpath(directory, PACKAGE)}"
    candidates = []
    for path in yaml_files(directory, benefit):
        with open(path) as file:
            cases = yaml.load(file, Loader=YAML_LOADER)
        for case in cases if isinstance(cases, list) else []:
            if not isinstance(case, dict) or set(case) - CASE_KEYS:
                continue
            period = str(case.get("period", ""))
            found = one_person(case.get("input") or {})
            if not (len(period) == 4 and period.isdigit()) or found is None:
                continue
            inputs, person = found
            if benefit in inputs or computed & set(inputs):
                continue
            expected = expected_benefit(case.get("output") or {}, benefit, int(period))
            margin = float(case.get("absolute_error_margin") or 0)
            if expected is None or expected <= margin:
                continue
            fixture = dict(
                file=os.path.relpath(path, PACKAGE),
                case=case.get("name"),
                period=int(period),
                inputs=inputs,
                expected=expected,
                margin=margin,
            )
            rank = (
                not any(inputs.get(name) for name in high_quarter),
                person is not None,
                -fixture["period"],
                len(candidates),
            )
            candidates.append((rank, fixture))
    if override:
        chosen = [
            fixture
            for _, fixture in candidates
            if (fixture["file"], fixture["case"])
            == (override["file"], override["case"])
        ]
        if chosen:
            return chosen[0], None
        return None, (
            f"FIXTURE_OVERRIDES case {override['case']!r} in {override['file']} "
            "is missing or does not qualify"
        )
    if candidates:
        return min(candidates, key=lambda candidate: candidate[0])[1], None
    return None, (
        "no one-person YAML case expects a positive benefit without setting "
        "a variable the program computes"
    )


def find_program(state, directory, benefit, eligibility, sources):
    names = set(sources)
    relative = os.path.relpath(directory, VARIABLES)

    def first(suffixes):
        return next((benefit + s for s in suffixes if benefit + s in names), None)

    def every(suffixes):
        return [benefit + s for s in suffixes if benefit + s in names]

    computed = {
        name
        for name, source in sources.items()
        if any(marker in source for marker in FORMULA_MARKERS)
    }
    # {input variable of this program: whether it is boolean}
    inputs = {
        name: bool(BOOL_PATTERN.search(sources[name]))
        for name in names - computed
        if name.startswith(benefit + "_")
    }
    high_quarter = every(HIGH_QUARTER_SUFFIXES)
    other_quarters = every(OTHER_QUARTER_SUFFIXES)
    weeks = first(WEEKS_SUFFIXES) or SHARED_WEEKS
    fixture, skip_reason = find_fixture(
        benefit,
        os.path.join(YAML_TESTS, relative),
        computed,
        high_quarter,
        FIXTURE_OVERRIDES.get(benefit),
    )
    return dict(
        id=benefit,
        state=state,
        directory=relative,
        benefit=benefit,
        eligibility=eligibility,
        high_quarter=high_quarter,
        other_quarters=other_quarters,
        # Quarter-wage inputs the contradictory-input test would leave positive.
        unrecognized_quarter_inputs=sorted(
            name
            for name in inputs
            if "quarter" in name
            and ("wage" in name or "earning" in name)
            and not name.endswith("_quarters_with_wages")
            and name not in high_quarter + other_quarters
        ),
        base_period=every(BASE_PERIOD_SUFFIXES),
        base_period_hours=every(BASE_PERIOD_HOURS_SUFFIXES),
        # Every numeric input of wages, hours or weeks worked, quarter counts
        # included, which the no-wages test sets to zero.
        work_history=sorted(
            name
            for name, is_bool in inputs.items()
            if not is_bool
            and name != weeks
            and ("wage" in name or name.endswith(("_hours", "_weeks")))
        ),
        dependents={
            name: False if is_bool else 0
            for name, is_bool in inputs.items()
            if "dependent" in name
        },
        allowances=every(ALLOWANCE_SUFFIXES),
        weekly_earnings=first(WEEKLY_EARNINGS_SUFFIXES),
        weekly_payable=first(WEEKLY_PAYABLE_SUFFIXES),
        weekly_benefit=first(WEEKLY_BENEFIT_SUFFIXES),
        weekly_hours=first(WEEKLY_HOURS_SUFFIXES),
        maximum=first(["_maximum_benefit_amount"]),
        weeks=weeks,
        fixture=fixture,
        skip_reason=skip_reason,
    )


def discover_programs():
    programs = []
    for state in sorted(os.listdir(VARIABLES)):
        if len(state) != 2 or not os.path.isdir(os.path.join(VARIABLES, state)):
            continue
        for agency in sorted(os.listdir(os.path.join(VARIABLES, state))):
            for name in PROGRAM_DIRECTORIES:
                directory = os.path.join(VARIABLES, state, agency, name)
                if not os.path.isdir(directory):
                    continue
                sources = variable_sources(directory)
                pairs = benefits_and_eligibility(state, set(sources))
                if not pairs:
                    programs.append(
                        dict(
                            id=os.path.relpath(directory, VARIABLES),
                            benefit=None,
                            fixture=None,
                            skip_reason="no benefit and eligibility variables found",
                        )
                    )
                for benefit, eligibility in pairs:
                    programs.append(
                        find_program(state, directory, benefit, eligibility, sources)
                    )
    return programs


PROGRAMS = discover_programs()

# --- End of discovery ---

# The 44 programs the model had when this test was written. Each must still
# be found; new programs are allowed and covered.
KNOWN_PROGRAMS = set(
    """
    ak_ui al_ui ar_ui az_ui ca_ui co_ui dc_ui fl_ui ga_ui ia_ui id_ui il_ui
    in_ui ks_ui ky_ui la_ui ma_ui md_ui me_ui mi_ui mn_ui mo_ui nc_ui nd_ui
    ne_ui nh_ui nj_unemployment_insurance nm_ui ny_ui oh_ui ok_ui or_ui pa_uc
    ri_ui sc_ui sd_ui tn_ui tx_ui ut_ui va_ui vt_ui wa_ui wi_ui wy_ui
    """.split()
)
# Programs allowed to have no YAML fixture, so their simulation tests skip,
# with the reason.
PROGRAMS_WITHOUT_FIXTURE = {}
# Programs that lack each input a test needs, so that test does not run for
# them. If a list no longer matches, a program's input may use a name the
# suffixes above do not know: add the suffix, or update the list.
PROGRAMS_WITHOUT = {
    "high_quarter": {"ar_ui", "nc_ui", "nj_unemployment_insurance", "oh_ui", "wv_ui"},
    "base_period": set(),
    "weekly_earnings": set(),
    "weekly_benefit": set(),
    "weekly_payable": {"nj_unemployment_insurance"},
    "maximum": {"ny_ui"},
}
# Programs that have each input few programs have, or a dependency allowance,
# which a test reads only where it is found.
PROGRAMS_WITH = {
    "weekly_hours": {"ny_ui", "ut_ui"},
    "base_period_hours": {"or_ui", "wa_ui"},
    "dependents": {"nj_unemployment_insurance"},
    "allowances": set(
        """
        ak_ui ct_ui ia_ui il_ui ma_ui md_ui me_ui mi_ui
        nj_unemployment_insurance nm_ui oh_ui pa_uc ri_ui
        """.split()
    ),
}
# Benefit variables that gate monetary eligibility other than through
# defined_for, with the reason. Read the formula before adding one; the
# behavioural gate test still requires a zero benefit for them.
ALTERNATIVE_GATES = {
    "ut_ui": (
        "ut_ui_weekly_benefit_amount multiplies by ut_ui_monetarily_eligible, "
        "and ut_ui is the lesser of the weekly payable amount times weeks and "
        "the weekly benefit amount times duration, so both are zero."
    ),
}
FIXTURE_WAGES = "fixture_wages"
HIGH_WAGES = "high_wages"
BOTH = (FIXTURE_WAGES, HIGH_WAGES)
# Programs that still pay on contradictory wage inputs, with the cases that
# pay and the reason. Those cases must fail; once a model is fixed, remove its
# entry.
KNOWN_HIGH_QUARTER_DEFECTS = {
    "ak_ui": (
        BOTH,
        "Eligibility reads base-period wages, quarter counts and adjusted "
        "wages, and the WBA reads adjusted wages. Zero high-quarter wages "
        "leave the wages unadjusted, so they pass.",
    ),
    "co_ui": (
        BOTH,
        "The WBA clips zero two-quarter wages up to the minimum, and "
        "eligibility reads only base-period wages and that WBA.",
    ),
    "ct_ui": (
        BOTH,
        "The WBA clips zero two-quarter wages up to the $44 minimum, and "
        "eligibility reads only base-period wages and that WBA.",
    ),
    "de_ui": (
        BOTH,
        "The WBA clips zero two-quarter wages up to the $20 minimum, and "
        "eligibility reads only base-period wages and that WBA.",
    ),
    "fl_ui": (
        BOTH,
        "Eligibility reads base-period wages, quarter counts and a ratio that "
        "zero high-quarter wages pass, and the WBA rises to the minimum.",
    ),
    "hi_ui": (
        BOTH,
        "The WBA clips zero high-quarter wages up to the $5 minimum, and "
        "eligibility reads base-period wages, that WBA and quarter counts.",
    ),
    "il_ui": (
        BOTH,
        "Eligibility reads base-period wages and the wages outside the high "
        "quarter, and the WBA clips a zero prior weekly wage up to the minimum.",
    ),
    "ks_ui": (
        BOTH,
        "The WBA clips zero high-quarter wages up to the minimum, and "
        "eligibility reads base-period wages, that WBA and quarter counts.",
    ),
    "la_ui": (
        BOTH,
        "Eligibility reads base-period wages and a ratio that zero "
        "high-quarter wages pass, and the WBA comes from base-period wages.",
    ),
    "mn_ui": (
        BOTH,
        "The first-account fixture qualifies on base-period wages (a "
        "subsequent account qualifies on subsequent covered wages), and the "
        "WBA is the larger of the base-period and high-quarter amounts.",
    ),
    "ok_ui": (
        BOTH,
        "Eligibility reads taxable base-period wages and a total-wage ratio "
        "that zero high-quarter wages pass, and the weekly benefit rate rises "
        "to the minimum.",
    ),
    "or_ui": (
        BOTH,
        "With base-period hours at zero, the wage route qualifies: it reads "
        "base-period wages and a ratio that zero high-quarter wages pass, and "
        "the WBA comes from base-period wages. The hours route, which needs "
        "no high-quarter wages, is not tested.",
    ),
    "ri_ui": (
        (HIGH_WAGES,),
        "The alternate test reads only base-period wages, so high ones "
        "qualify, and the WBA clips zero quarter wages up to the minimum.",
    ),
    "tx_ui": (
        BOTH,
        "The WBA clips zero high-quarter wages up to the minimum, and "
        "eligibility reads base-period wages, that WBA and quarter counts.",
    ),
    "wy_ui": (
        BOTH,
        "Eligibility reads base-period wages and a ratio that zero "
        "high-quarter wages pass, and the WBA rises to the minimum.",
    ),
}
# Programs with an hours route that needs no high-quarter wages, with the
# reason. The contradictory-input test zeroes their base-period hours, so the
# wage route is the one tested; other programs keep the fixture's hours.
HOURS_ROUTES = {
    "or_ui": (
        "or_ui_monetarily_eligible accepts the wage route or the hours route, "
        "and the hours route reads only base-period hours."
    ),
}
# Inputs that put a program's weekly earnings on its partial-benefit path.
# Without them the program pays nothing on any earnings, so the earnings grid
# checks nothing.
PARTIAL_BENEFIT_INPUTS = {
    "nj_unemployment_insurance": {
        "nj_unemployment_insurance_working_less_than_full_time": True,
    },
}
# Claims that replace a fixture's wages in the dollar-cap test, because the
# fixture's claim reaches its duration limit before its dollar cap. In each,
# the wage-based ceiling binds below the duration-limited amount.
CAP_CLAIMS = {
    # 2024: the WBA is ceil((2,613 + 2,613) / 52 - 0.5) = $100, so 14 weeks
    # pay $1,400, above the maximum of 25% x $5,400 = $1,350.
    "al_ui": {
        "al_ui_high_quarter_wages": 2_613,
        "al_ui_second_high_quarter_wages": 2_613,
        "al_ui_base_period_wages": 5_400,
        "al_ui_quarters_with_wages": 3,
    },
    # 2026: the WBA is 4.25% x $10,000 = $425, so 16 weeks pay $6,800, above
    # the maximum of floor($15,001 / 3) = $5,000.
    "ks_ui": {
        "ks_ui_high_quarter_wages": 10_000,
        "ks_ui_base_period_wages": 15_001,
        "ks_ui_quarters_with_wages": 2,
    },
}
# Partial claims that must still reach the dollar cap, because reduced weekly
# payments continue past the duration that sets the maximum benefit amount.
PARTIAL_CAP_CLAIMS = {
    # 2024 (the fixture's year): CAP_CLAIMS' wages give a $100 WBA and a
    # $1,350 maximum. $60 of weekly earnings less the one-third disregard
    # ($33.33) leaves $26.67, so each week pays round($100 - $26.67) = $73.
    # 20 weeks less the waiting week pay 19 x $73 = $1,387, so the claim
    # stops at $1,350, not after 14 payments ($1,022) (Code of Ala.
    # §§ 25-4-73(a) and 25-4-74(a)).
    "al_ui": {
        **CAP_CLAIMS["al_ui"],
        "al_ui_weekly_earnings": 60,
        "weeks_unemployed": 20,
    },
}
# Programs whose maximum benefit amount is the duration times the weekly
# benefit amount, so the dollar cap cannot bind apart from the duration limit.
DURATION_DEFINED_CAPS = {
    "mi_ui": "mi_ui_maximum_benefit_amount is mi_ui_max_weeks times the WBA.",
    "nc_ui": "nc_ui_maximum_benefit_amount is the WBA times nc_ui_max_weeks.",
}
HIGH_BASE_PERIOD_WAGES = 100_000
# Fixed weekly earnings, with fractional cents, beside the WBA-relative grid.
# 154, 300 and 461 are the New York fixture's partial benefit credit, a point
# inside its earnings taper and the first earnings that pay nothing.
FIXED_WEEKLY_EARNINGS = [
    25,
    59.99,
    60.99,
    100.5,
    150.005,
    154,
    250,
    300,
    400,
    461,
    700,
    1_500,
]
WEEKLY_HOURS = [hours / 2 for hours in range(121)] + [168]
FULL_YEAR_WEEKS = 52
# Lifts the maximum benefit amount far above any annual benefit.
UNCAPPED = 1e9
# Benefits are float32, so allow a cent of noise.
TOLERANCE = 0.01
# Programs whose annual benefit is rounded down below the cap, with the most
# it can fall short; the others must reach the cap within TOLERANCE.
CAP_ROUNDING = {
    # co_ui rounds the annual benefit down to whole dollars.
    "co_ui": 1,
}


class KnownPositivePayment(Exception):
    """A KNOWN_HIGH_QUARTER_DEFECTS case paid, as listed."""


class KnownNewYorkEarningsDefect(Exception):
    """New York did not apply the statutory partial-benefit earnings rule."""


def programs_with(role):
    return [
        pytest.param(program, id=program["id"])
        for program in PROGRAMS
        if program["benefit"] and program[role]
    ]


def contradictory_input_cases():
    params = []
    for program in PROGRAMS:
        if not (program["benefit"] and program["high_quarter"]):
            continue
        scenarios, reason = KNOWN_HIGH_QUARTER_DEFECTS.get(program["id"], ((), None))
        for scenario in BOTH:
            marks = []
            if scenario in scenarios:
                marks.append(
                    pytest.mark.xfail(
                        raises=KnownPositivePayment, strict=True, reason=reason
                    )
                )
            params.append(
                pytest.param(
                    program, scenario, id=f"{program['id']}-{scenario}", marks=marks
                )
            )
    return params


def earnings_cases():
    params = []
    for program in PROGRAMS:
        if not (program["benefit"] and program["weekly_earnings"]):
            continue
        marks = []
        if program["id"] == "ny_ui":
            marks.append(
                pytest.mark.xfail(
                    raises=KnownNewYorkEarningsDefect,
                    strict=True,
                    reason=(
                        "The model applies hours tiers while NYSDOL now applies "
                        "Labor Law 590(5)(c) and 525; rebuilding the New York "
                        "model will remove this marker."
                    ),
                )
            )
        params.append(pytest.param(program, id=program["id"], marks=marks))
    return params


@pytest.fixture(scope="module")
def tax_benefit_system():
    from policyengine_us.system import system

    return system


def require_fixture(program):
    if program["fixture"] is None:
        pytest.skip(f"{program['id']}: {program['skip_reason']}")
    return program["fixture"]


def situation(tax_benefit_system, program, rows):
    """The fixture's person, changed by each row, in its own household."""
    fixture = program["fixture"]
    year = str(fixture["period"])
    result = {entity.plural: {} for entity in tax_benefit_system.entities}
    for index, changes in enumerate(rows):
        person = f"person_{index}"
        inputs = {
            **fixture["inputs"],
            **changes,
            # Every current fixture sets this same value.
            "state_code": program["state"].upper(),
        }
        values = {entity.key: {} for entity in tax_benefit_system.entities}
        for name, value in inputs.items():
            if isinstance(value, dict):
                value = {str(period): v for period, v in value.items()}
            else:
                value = {year: value}
            values[tax_benefit_system.variables[name].entity.key][name] = value
        for entity in tax_benefit_system.entities:
            if entity.is_person:
                result[entity.plural][person] = values[entity.key]
            else:
                result[entity.plural][f"{entity.key}_{index}"] = {
                    "members": [person],
                    **values[entity.key],
                }
    return result


def calculate(tax_benefit_system, program, names, rows):
    """{name: one value per row}, from one Simulation with a household per row.

    Every row must change the same variables: a variable set for one person
    is set for all, at its default for the others.
    """
    assert len({frozenset(row) for row in rows}) == 1, "rows change different inputs"
    simulation = Simulation(
        tax_benefit_system=tax_benefit_system,
        situation=situation(tax_benefit_system, program, rows),
    )
    year = program["fixture"]["period"]
    return {
        name: [float(value) for value in simulation.calculate(name, year)]
        for name in names
    }


def nonfinite(values):
    """{name: positions of non-finite values}, for the names that have any."""
    found = {
        name: [i for i, value in enumerate(series) if not math.isfinite(value)]
        for name, series in values.items()
    }
    return {name: positions for name, positions in found.items() if positions}


def test_discovery_finds_every_program():
    unnamed = [p["id"] for p in PROGRAMS if p["benefit"] is None]
    assert not unnamed, (
        "These UI directories have no <prefix>_monetarily_eligible (or "
        f"<prefix>_eligible) variable beside a <prefix> benefit: {unnamed}"
    )
    ids = [p["id"] for p in PROGRAMS]
    assert len(ids) == len(set(ids)), sorted(ids)
    missing = KNOWN_PROGRAMS - set(ids)
    assert not missing, f"Discovery no longer finds {sorted(missing)}."


def test_every_program_has_a_fixture():
    missing = {
        p["id"]: p["skip_reason"]
        for p in PROGRAMS
        if p["benefit"] and p["fixture"] is None
    }
    assert set(missing) == set(PROGRAMS_WITHOUT_FIXTURE), (
        "Programs without an eligible YAML fixture, whose invariant tests "
        f"skip, changed: {missing}; PROGRAMS_WITHOUT_FIXTURE lists "
        f"{sorted(PROGRAMS_WITHOUT_FIXTURE)}."
    )


def test_every_program_input_is_recognized():
    programs = {p["id"]: p for p in PROGRAMS if p["benefit"]}
    without = {
        role: {i for i, p in programs.items() if not p[role]}
        for role in PROGRAMS_WITHOUT
    }
    assert without == PROGRAMS_WITHOUT, (
        "Programs lacking each input changed; check for an input under a new "
        f"name. Found {without}, expected {PROGRAMS_WITHOUT}."
    )
    having = {
        role: {i for i, p in programs.items() if p[role]} for role in PROGRAMS_WITH
    }
    assert having == PROGRAMS_WITH, (
        "Programs having each rare variable changed; check for one under a new "
        f"name. Found {having}, expected {PROGRAMS_WITH}."
    )
    unrecognized = {
        i: p["unrecognized_quarter_inputs"]
        for i, p in programs.items()
        if p["unrecognized_quarter_inputs"]
    }
    assert not unrecognized, (
        "The contradictory-input test leaves these quarter-wage inputs "
        "positive; add their suffix to HIGH_QUARTER_SUFFIXES or "
        f"OTHER_QUARTER_SUFFIXES: {unrecognized}"
    )
    for table, role in (
        (KNOWN_HIGH_QUARTER_DEFECTS, "high_quarter"),
        (HOURS_ROUTES, "base_period_hours"),
        (CAP_CLAIMS, "maximum"),
        (DURATION_DEFINED_CAPS, "maximum"),
        (CAP_ROUNDING, "maximum"),
        (FIXTURE_OVERRIDES, "benefit"),
        (PARTIAL_BENEFIT_INPUTS, "weekly_earnings"),
        (PROGRAMS_WITHOUT_FIXTURE, "benefit"),
    ):
        stale = {i for i in table if not programs.get(i, {}).get(role)}
        assert not stale, f"{sorted(stale)} lack {role}, so their entries do nothing."
    scenarios = {s for listed, _ in KNOWN_HIGH_QUARTER_DEFECTS.values() for s in listed}
    assert scenarios <= set(BOTH), scenarios


def test_changed_inputs_are_person_year_inputs(tax_benefit_system):
    """Every wage, earnings, hours, weeks, claim or dependents input a test
    changes is a Person, YEAR variable without a formula, and the discovered
    ones are numeric."""
    problems = {}
    for program in PROGRAMS:
        if not program["benefit"]:
            continue
        discovered = {
            *program["high_quarter"],
            *program["other_quarters"],
            *program["base_period"],
            *program["base_period_hours"],
            *program["work_history"],
            program["weekly_earnings"],
            program["weekly_hours"],
            program["weeks"],
        } - {None}
        named = {
            *program["dependents"],
            *PARTIAL_BENEFIT_INPUTS.get(program["id"], {}),
            *CAP_CLAIMS.get(program["id"], {}),
        }
        for name in sorted(discovered | named):
            variable = tax_benefit_system.variables.get(name)
            if variable is None:
                problems[name] = ["not a variable"]
                continue
            issues = []
            if variable.entity.key != "person":
                issues.append(f"entity {variable.entity.key}")
            if variable.definition_period != "year":
                issues.append(f"period {variable.definition_period}")
            if not variable.is_input_variable():
                issues.append("has a formula")
            if name in discovered and variable.value_type not in (int, float):
                issues.append(f"type {variable.value_type.__name__}")
            if issues:
                problems[name] = issues
    assert not problems, problems


@pytest.mark.parametrize("program", programs_with("benefit"))
def test_fixture_reproduces_its_yaml_benefit(program, tax_benefit_system):
    fixture = require_fixture(program)
    values = calculate(tax_benefit_system, program, [program["benefit"]], [{}])
    assert values[program["benefit"]][0] == pytest.approx(
        fixture["expected"], abs=max(fixture["margin"], TOLERANCE)
    ), f"{fixture['file']}: {fixture['case']}"


@pytest.mark.parametrize("program", programs_with("benefit"))
def test_benefit_is_defined_for_monetary_eligibility(program, tax_benefit_system):
    benefit = program["benefit"]
    gate = tax_benefit_system.variables[benefit].defined_for
    gate = getattr(gate, "name", gate)
    if benefit in ALTERNATIVE_GATES:
        assert gate != program["eligibility"], (
            f"{benefit} is now defined_for {gate}; remove it from ALTERNATIVE_GATES."
        )
    else:
        assert gate == program["eligibility"], (
            f"{benefit} is defined_for {gate!r}, not {program['eligibility']}, "
            "so it can pay people who fail monetary eligibility."
        )


@pytest.mark.parametrize("program", programs_with("benefit"))
def test_no_benefit_without_monetary_eligibility(program, tax_benefit_system):
    require_fixture(program)
    values = calculate(
        tax_benefit_system,
        program,
        [program["benefit"]],
        [{program["eligibility"]: False}],
    )
    assert not nonfinite(values), values
    assert values[program["benefit"]][0] == pytest.approx(0, abs=TOLERANCE)


@pytest.mark.parametrize("program", programs_with("benefit"))
def test_no_wages_pay_nothing(program, tax_benefit_system):
    """Every wage, quarter-count, hours and qualifying-weeks input is zero,
    and so are weekly earnings."""
    require_fixture(program)
    assert program["work_history"], f"{program['id']} has no wage inputs."
    changes = {name: 0 for name in program["work_history"]}
    changes[program["weekly_earnings"]] = 0
    values = calculate(tax_benefit_system, program, [program["benefit"]], [changes])
    assert not nonfinite(values), values
    assert values[program["benefit"]][0] == pytest.approx(0, abs=TOLERANCE), (
        f"{program['benefit']} pays {values} with zero {program['work_history']}."
    )


@pytest.mark.parametrize("program, scenario", contradictory_input_cases())
def test_contradictory_wage_inputs_pay_nothing(program, scenario, tax_benefit_system):
    """Every quarter-wage input drops to zero, and so do base-period hours
    where HOURS_ROUTES names them, with the fixture's base-period wages or
    high ones. Weekly earnings drop to zero, so a fixture's partial earnings
    cannot hide a full weekly benefit."""
    fixture = require_fixture(program)
    inputs = fixture["inputs"]
    for role in ("base_period", "high_quarter"):
        assert any((inputs.get(name) or 0) > 0 for name in program[role]), (
            f"{fixture['file']}: {fixture['case']} sets no positive "
            f"{program[role]}, so it cannot test contradictory wage inputs."
        )
    zeroed = program["high_quarter"] + program["other_quarters"]
    if program["id"] in HOURS_ROUTES:
        zeroed += program["base_period_hours"]
    changes = {name: 0 for name in zeroed}
    changes[program["weekly_earnings"]] = 0
    if scenario == HIGH_WAGES:
        changes.update(
            {
                name: HIGH_BASE_PERIOD_WAGES
                for name in program["base_period"]
                if TAXABLE_MARKER not in name
            }
        )
    values = calculate(tax_benefit_system, program, [program["benefit"]], [changes])
    assert not nonfinite(values), values
    benefit = values[program["benefit"]][0]
    assert benefit >= -TOLERANCE, values
    if benefit > TOLERANCE:
        message = f"{program['benefit']} pays {benefit} with {changes}."
        scenarios, reason = KNOWN_HIGH_QUARTER_DEFECTS.get(program["id"], ((), None))
        if scenario in scenarios:
            raise KnownPositivePayment(f"{message} {reason}")
        pytest.fail(message)


@pytest.mark.parametrize("program", earnings_cases())
def test_weekly_earnings_never_raise_or_negate_the_benefit(program, tax_benefit_system):
    require_fixture(program)
    earnings = program["weekly_earnings"]
    base = {**PARTIAL_BENEFIT_INPUTS.get(program["id"], {}), **program["dependents"]}
    weekly = calculate(
        tax_benefit_system,
        program,
        [program["weekly_benefit"]],
        [{**base, earnings: 0}],
    )[program["weekly_benefit"]][0]
    assert math.isfinite(weekly) and weekly > TOLERANCE, (
        f"{program['weekly_benefit']} is {weekly} at zero {earnings}."
    )
    points = sorted(
        {
            *(round(weekly * step / 100, 2) for step in range(301)),
            round(weekly - 0.01, 2),
            round(weekly + 0.01, 2),
            round(weekly * 5, 2),
            *FIXED_WEEKLY_EARNINGS,
        }
    )
    names = [program["benefit"]]
    if program["weekly_payable"]:
        names.append(program["weekly_payable"])
    values = calculate(
        tax_benefit_system,
        program,
        names + program["allowances"],
        [{**base, earnings: point} for point in points],
    )
    assert not nonfinite(values), {
        name: [points[i] for i in positions]
        for name, positions in nonfinite(values).items()
    }
    allowances = {
        name: [p for p, value in zip(points, values[name]) if abs(value) > TOLERANCE]
        for name in program["allowances"]
    }
    assert not any(allowances.values()), (
        f"Dependency allowances are nonzero without dependents: {allowances}"
    )
    problems = {}
    for name in names:
        series = values[name]
        negative = [p for p, value in zip(points, series) if value < -TOLERANCE]
        rises = [
            (points[i], points[i + 1])
            for i in range(len(points) - 1)
            if series[i + 1] > series[i] + TOLERANCE
        ]
        if negative or rises:
            problems[name] = dict(negative_at=negative, rises_between=rises)
    assert not problems, f"By {earnings}: {problems}"
    for name in names:
        assert values[name][-1] == pytest.approx(0, abs=TOLERANCE), (
            f"{name} still pays {values[name][-1]} at {earnings} of {points[-1]}."
        )
    # The weekly payable amount where the program has one, else the benefit.
    series = values[names[-1]]
    full = series[0]
    assert values[program["benefit"]][0] > TOLERANCE and full > TOLERANCE, (
        f"{names} pay nothing at zero {earnings}."
    )
    if program["id"] == "ny_ui":
        # Labor Law §§ 525 and 590(5)(c): this fixture's $307 WBA gives a
        # ceil(max(50% * $307, $100)) = $154 credit. Thus $154 earnings pay
        # $307, $300 pay $307 - ($300 - $154) = $161, and $461 pay $0.
        credit = math.ceil(max(weekly * 0.5, 100))
        expected = [max(weekly - max(point - credit, 0), 0) for point in points]
        mismatches = [
            (point, actual, statutory)
            for point, actual, statutory in zip(points, series, expected)
            if actual != pytest.approx(statutory, abs=TOLERANCE)
        ]
        if mismatches:
            raise KnownNewYorkEarningsDefect(
                f"ny_ui_weekly_payable differs from statute: {mismatches[:5]}"
            )
    reduced = [
        p for p, value in zip(points, series) if TOLERANCE < value < full - TOLERANCE
    ]
    assert reduced, (
        f"No {earnings} pays {names[-1]} between 0 and {full}: "
        f"{dict(zip(points, series))}"
    )


@pytest.mark.parametrize(
    "program",
    [p for p in programs_with("weekly_hours") if p.values[0]["id"] != "ny_ui"],
)
def test_weekly_hours_never_raise_the_payment(program, tax_benefit_system):
    require_fixture(program)
    payable = program["weekly_payable"]
    assert payable, f"{program['id']} has no weekly payable amount."
    base = {**program["dependents"], program["weekly_earnings"]: 0}
    series = calculate(
        tax_benefit_system,
        program,
        [payable],
        [{**base, program["weekly_hours"]: hours} for hours in WEEKLY_HOURS],
    )[payable]
    assert all(math.isfinite(value) and value >= -TOLERANCE for value in series), dict(
        zip(WEEKLY_HOURS, series)
    )
    rises = [
        (WEEKLY_HOURS[i], WEEKLY_HOURS[i + 1])
        for i in range(len(WEEKLY_HOURS) - 1)
        if series[i + 1] > series[i] + TOLERANCE
    ]
    assert not rises, f"{payable} rises with hours: {rises}"
    full = series[0]
    assert full > TOLERANCE, f"{payable} is {full} at zero hours."
    assert series[-1] == pytest.approx(0, abs=TOLERANCE), (
        f"{payable} still pays {series[-1]} at {WEEKLY_HOURS[-1]} hours."
    )


@pytest.mark.parametrize("program", programs_with("maximum"))
def test_annual_benefit_reaches_the_maximum_benefit_amount(program, tax_benefit_system):
    fixture = require_fixture(program)
    claim = {
        **CAP_CLAIMS.get(program["id"], {}),
        **program["dependents"],
        program["weekly_earnings"]: 0,
        program["weeks"]: FULL_YEAR_WEEKS,
    }
    # The fixture's own wages and earnings over the same weeks, checked
    # against the upper bound only.
    variables = tax_benefit_system.variables
    own = {
        name: fixture["inputs"].get(name, variables[name].default_value)
        for name in claim
    }
    own.update({**program["dependents"], program["weeks"]: FULL_YEAR_WEEKS})
    names = [program["benefit"], program["maximum"], program["eligibility"]]
    values = calculate(tax_benefit_system, program, names, [claim, own])
    # Its own Simulation, since the lifted maximum overrides a formula.
    lifted = calculate(
        tax_benefit_system,
        program,
        [program["benefit"]],
        [{**claim, program["maximum"]: UNCAPPED}],
    )[program["benefit"]]
    assert not nonfinite({**values, "uncapped": lifted}), (values, lifted)
    own_benefit, own_maximum = (values[name][1] for name in names[:2])
    assert own_benefit <= own_maximum + TOLERANCE, (
        f"{program['benefit']} pays {own_benefit} over {FULL_YEAR_WEEKS} weeks "
        f"with {own}, above its {program['maximum']} of {own_maximum}."
    )
    benefit, maximum, eligible = (values[name][0] for name in names)
    uncapped = lifted[0]
    assert eligible, f"{program['eligibility']} is false for {claim}."
    assert maximum > TOLERANCE, f"{program['maximum']} is {maximum} for {claim}."
    assert benefit <= maximum + TOLERANCE, (
        f"{program['benefit']} pays {benefit} over {FULL_YEAR_WEEKS} weeks, "
        f"above its {program['maximum']} of {maximum}."
    )
    if program["id"] in DURATION_DEFINED_CAPS:
        return
    assert uncapped > maximum + TOLERANCE, (
        f"Without its {program['maximum']} of {maximum}, {program['benefit']} "
        f"pays {uncapped}, so the cap does not bind; see CAP_CLAIMS."
    )
    assert benefit >= maximum - CAP_ROUNDING.get(program["id"], TOLERANCE), (
        f"{program['benefit']} pays {benefit}, below its {program['maximum']} "
        f"of {maximum}, though {uncapped} without it."
    )


@pytest.mark.parametrize(
    "program",
    [
        pytest.param(program, id=program["id"])
        for program in PROGRAMS
        if program["id"] in PARTIAL_CAP_CLAIMS
    ],
)
def test_partial_claim_reaches_the_maximum_benefit_amount(program, tax_benefit_system):
    require_fixture(program)
    claim = {**PARTIAL_CAP_CLAIMS[program["id"]], **program["dependents"]}
    names = [program["benefit"], program["maximum"]]
    values = calculate(tax_benefit_system, program, names, [claim])
    benefit, maximum = (values[name][0] for name in names)
    lifted = calculate(
        tax_benefit_system,
        program,
        [program["benefit"]],
        [{**claim, program["maximum"]: UNCAPPED}],
    )[program["benefit"]][0]
    assert maximum > TOLERANCE, f"{program['maximum']} is {maximum} for {claim}."
    assert lifted > maximum + TOLERANCE, (
        f"Without its {program['maximum']} of {maximum}, {program['benefit']} "
        f"pays {lifted} on {claim}, so the cap does not bind."
    )
    assert abs(benefit - maximum) <= TOLERANCE, (
        f"{program['benefit']} pays {benefit} on the partial claim {claim}, "
        f"not its {program['maximum']} of {maximum}."
    )


def test_partial_cap_claims_name_programs():
    assert set(PARTIAL_CAP_CLAIMS) <= {program["id"] for program in PROGRAMS}


@pytest.mark.parametrize("program", programs_with("benefit"))
def test_weeks_claimed_reach_the_benefit(program, tax_benefit_system):
    require_fixture(program)
    base = {**program["dependents"], program["weekly_earnings"]: 0}
    values = calculate(
        tax_benefit_system,
        program,
        [program["benefit"]],
        [{**base, program["weeks"]: weeks} for weeks in (0, FULL_YEAR_WEEKS)],
    )
    assert not nonfinite(values), values
    none, full_year = values[program["benefit"]]
    assert none == pytest.approx(0, abs=TOLERANCE), (
        f"{program['benefit']} pays {none} with zero {program['weeks']}."
    )
    assert full_year > TOLERANCE, (
        f"{program['benefit']} pays nothing with {FULL_YEAR_WEEKS} {program['weeks']}."
    )
