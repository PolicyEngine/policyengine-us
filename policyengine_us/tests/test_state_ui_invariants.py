"""Invariants for every state unemployment insurance model.

Independent reviews of the state unemployment insurance (UI) models found the
same four defects in more than one state. Each test below checks one of them
over every state program it finds, so a state added later is covered without
edits:

1. Eligibility gate: the annual benefit is zero for anyone who fails monetary
   eligibility. Each benefit variable is defined_for its state's monetary
   eligibility variable, unless ALTERNATIVE_GATES names it with the reason its
   formula gates another way; for every state, forcing eligibility off must
   leave no benefit.
2. Impossible wage inputs: zero high-quarter wages means no wages in any
   quarter, so no claim can exist, whatever the base-period wages say. The
   test zeroes every quarter-wage input, keeps base-period wages and quarter
   counts as the fixture sets them, and runs again with high base-period
   wages. KNOWN_HIGH_QUARTER_DEFECTS lists the programs that still pay, each
   with the reason; their cases are strict expected failures, so fixing one
   fails the test until its entry is removed.
3. Partial earnings: neither the annual benefit nor the weekly payable amount
   is ever negative or rises as weekly earnings rise, including at fractional
   cents. The weekly amount is checked because a fixture that reaches its
   dollar cap keeps the annual benefit flat while the weekly amount moves.
4. Dollar cap: with 52 weeks claimed, the annual benefit stays within the
   claim's maximum benefit amount. The model allows one claim per benefit
   year, so a year's payments never exceed that claim's maximum. The test
   zeroes dependents inputs, since some states pay dependents' allowances
   outside the cap. New York and New Jersey have no maximum benefit amount
   variable, so this test does not cover them.

Programs come from the variable tree: a directory named unemployment_insurance
or unemployment_compensation under gov/states/<st>/<agency>/ holding a
variable <prefix>_monetarily_eligible (or <prefix>_eligible) beside a benefit
variable <prefix>. Each test's input is found by name from that prefix, so
older programs (pa_uc, nj_unemployment_insurance) are covered too, and a test
runs only for the programs that have its input. PROGRAMS_WITHOUT lists the
programs that lack each input, so an input under a new name fails a test
instead of dropping a program silently.

Each program's eligible household comes from its own YAML tests. A case
qualifies if it expects a positive benefit, sets no variable its program
computes and describes one person. Among those, the test prefers a case that
sets high-quarter wages, then a flat input mapping over a one-person
people/households structure, then the latest period, then file order (the
benefit's own file, then integration.yaml, then the rest). The discovery code
reads files with os and yaml only, so a script can run it without the model
to print each state's fixture.
"""

import os

import pytest
import yaml

from policyengine_us import Simulation

# --- Discovery: os and yaml only ---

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
WEEKS_SUFFIXES = ("_weeks_unemployed", "_weeks_claimed")
SHARED_WEEKS = "weeks_unemployed"
GROUPS = ("tax_units", "spm_units", "households", "families", "marital_units")
CASE_KEYS = {"name", "period", "absolute_error_margin", "input", "output"}
FORMULA_MARKERS = ("def formula", "adds =", "subtracts =")
YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def variable_sources(directory):
    """{variable name: source} for the variable files under a directory."""
    sources = {}
    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith(".py") and file != "__init__.py":
                with open(os.path.join(root, file)) as source:
                    sources[file[:-3]] = source.read()
    return sources


def benefit_and_eligibility(state, names):
    for suffix in ELIGIBILITY_SUFFIXES:
        for name in sorted(names):
            prefix = name[: -len(suffix)]
            if (
                name.endswith(suffix)
                and prefix in names
                and prefix.startswith(state + "_")
            ):
                return prefix, name
    return None, None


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


def find_fixture(benefit, directory, computed, high_quarter):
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
    if candidates:
        return min(candidates, key=lambda candidate: candidate[0])[1], None
    return None, (
        "no one-person YAML case expects a positive benefit without setting "
        "a variable the program computes"
    )


def find_program(state, directory):
    sources = variable_sources(directory)
    names = set(sources)
    benefit, eligibility = benefit_and_eligibility(state, names)
    relative = os.path.relpath(directory, VARIABLES)
    program = dict(
        id=benefit or relative,
        state=state,
        directory=relative,
        benefit=benefit,
        eligibility=eligibility,
        high_quarter=[],
        other_quarters=[],
        unrecognized_quarter_inputs=[],
        base_period=[],
        weekly_earnings=None,
        weekly_payable=None,
        maximum=None,
        weeks=SHARED_WEEKS,
        fixture=None,
        skip_reason="no benefit and eligibility variables found",
    )
    if benefit is None:
        return program

    def first(suffixes):
        return next((benefit + s for s in suffixes if benefit + s in names), None)

    def every(suffixes):
        return [benefit + s for s in suffixes if benefit + s in names]

    computed = {
        name
        for name, source in sources.items()
        if any(marker in source for marker in FORMULA_MARKERS)
    }
    high_quarter = every(HIGH_QUARTER_SUFFIXES)
    other_quarters = every(OTHER_QUARTER_SUFFIXES)
    fixture, skip_reason = find_fixture(
        benefit, os.path.join(YAML_TESTS, relative), computed, high_quarter
    )
    program.update(
        high_quarter=high_quarter,
        other_quarters=other_quarters,
        # Quarter-wage inputs the zero-quarter-wage test would leave positive.
        unrecognized_quarter_inputs=sorted(
            name
            for name in names - computed
            if name.startswith(benefit + "_")
            and "quarter" in name
            and ("wage" in name or "earning" in name)
            and not name.endswith("_quarters_with_wages")
            and name not in high_quarter + other_quarters
        ),
        base_period=every(BASE_PERIOD_SUFFIXES),
        weekly_earnings=first(WEEKLY_EARNINGS_SUFFIXES),
        weekly_payable=first(WEEKLY_PAYABLE_SUFFIXES),
        maximum=first(["_maximum_benefit_amount"]),
        weeks=first(WEEKS_SUFFIXES) or SHARED_WEEKS,
        fixture=fixture,
        skip_reason=skip_reason,
    )
    return program


def discover_programs():
    programs = []
    for state in sorted(os.listdir(VARIABLES)):
        if len(state) != 2 or not os.path.isdir(os.path.join(VARIABLES, state)):
            continue
        for agency in sorted(os.listdir(os.path.join(VARIABLES, state))):
            for name in PROGRAM_DIRECTORIES:
                directory = os.path.join(VARIABLES, state, agency, name)
                if os.path.isdir(directory):
                    programs.append(find_program(state, directory))
    return programs


PROGRAMS = discover_programs()

# --- End of discovery ---

# The model had 43 state UI programs when this test was written; far fewer
# means discovery has stopped finding them.
MIN_PROGRAMS = 40
# Programs allowed to have no YAML fixture, so their simulation tests skip.
MAX_PROGRAMS_WITHOUT_FIXTURE = 3
# Programs that lack each input a test needs, so that test does not run for
# them. If a list no longer matches, a program's input may use a name the
# suffixes above do not know: add the suffix, or update the list.
PROGRAMS_WITHOUT = {
    "high_quarter": {"ar_ui", "nc_ui", "nj_unemployment_insurance", "oh_ui"},
    "base_period": set(),
    "weekly_earnings": set(),
    "weekly_payable": {"nj_unemployment_insurance"},
    "maximum": {"nj_unemployment_insurance", "ny_ui"},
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
# Programs that still pay with zero wages in every quarter, with the reason.
# Their test_zero_high_quarter_wages_pay_nothing cases must fail; once a model
# is fixed, remove its entry.
KNOWN_HIGH_QUARTER_DEFECTS = {
    "ak_ui": (
        "Eligibility reads base-period wages, quarter counts and adjusted "
        "wages, and the WBA reads adjusted wages. Zero high-quarter wages "
        "leave the wages unadjusted, so they pass."
    ),
    "co_ui": (
        "The WBA clips zero two-quarter wages up to the minimum, and "
        "eligibility reads only base-period wages and that WBA."
    ),
    "fl_ui": (
        "Eligibility reads base-period wages, quarter counts and a ratio that "
        "zero high-quarter wages pass, and the WBA rises to the minimum."
    ),
    "il_ui": (
        "Eligibility reads base-period wages and the wages outside the high "
        "quarter, and the WBA clips a zero prior weekly wage up to the minimum."
    ),
    "ks_ui": (
        "The WBA clips zero high-quarter wages up to the minimum, and "
        "eligibility reads base-period wages, that WBA and quarter counts."
    ),
    "la_ui": (
        "Eligibility reads base-period wages and a ratio that zero "
        "high-quarter wages pass, and the WBA comes from base-period wages."
    ),
    "mn_ui": (
        "Eligibility reads only base-period wages, and the WBA is the larger "
        "of the base-period and high-quarter amounts."
    ),
    "ok_ui": (
        "The high-quarter test reads taxable base-period wages and a ratio "
        "that zero high-quarter wages pass, and the weekly benefit rate rises "
        "to the minimum."
    ),
    "or_ui": (
        "The wage route's ratio passes at zero high-quarter wages, the hours "
        "route reads only hours, and the WBA comes from base-period wages."
    ),
    "ri_ui": (
        "The alternate test reads only base-period wages, so high ones "
        "qualify, and the WBA clips zero quarter wages up to the minimum."
    ),
    "tx_ui": (
        "The WBA clips zero high-quarter wages up to the minimum, and "
        "eligibility reads base-period wages, that WBA and quarter counts."
    ),
    "wy_ui": (
        "Eligibility reads base-period wages and a ratio that zero "
        "high-quarter wages pass, and the WBA rises to the minimum."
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
PERSON = "person"
HIGH_BASE_PERIOD_WAGES = 100_000
WEEKLY_EARNINGS = [0, 25, 59.99, 60.99, 100.5, 150.005, 250, 400, 700, 1_500]
FULL_YEAR_WEEKS = 52
# Benefits are float32, so allow a cent of noise.
TOLERANCE = 0.01


def programs_with(role, expected_failures=None):
    expected_failures = expected_failures or {}
    params = []
    for program in PROGRAMS:
        if not (program["benefit"] and program[role]):
            continue
        reason = expected_failures.get(program["id"])
        marks = (
            [pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)]
            if reason
            else []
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


def situation(tax_benefit_system, program, changes):
    """The fixture's person, with changes, in one instance of each group."""
    fixture = program["fixture"]
    year = str(fixture["period"])
    inputs = {**fixture["inputs"], **changes, "state_code": program["state"].upper()}
    values = {entity.key: {} for entity in tax_benefit_system.entities}
    for name, value in inputs.items():
        if isinstance(value, dict):
            value = {str(period): v for period, v in value.items()}
        else:
            value = {year: value}
        values[tax_benefit_system.variables[name].entity.key][name] = value
    result = {}
    for entity in tax_benefit_system.entities:
        if entity.is_person:
            result[entity.plural] = {PERSON: values[entity.key]}
        else:
            result[entity.plural] = {
                entity.key: {"members": [PERSON], **values[entity.key]}
            }
    return result


def calculate(tax_benefit_system, program, names, **changes):
    """The fixture person's values of names, after changing some inputs."""
    simulation = Simulation(situation=situation(tax_benefit_system, program, changes))
    year = program["fixture"]["period"]
    return [float(simulation.calculate(name, year)[0]) for name in names]


def test_discovery_finds_every_program():
    unnamed = [p["directory"] for p in PROGRAMS if p["benefit"] is None]
    assert not unnamed, (
        "These UI directories have no <prefix>_monetarily_eligible (or "
        f"<prefix>_eligible) variable beside a <prefix> benefit: {unnamed}"
    )
    assert len(PROGRAMS) >= MIN_PROGRAMS, [p["id"] for p in PROGRAMS]


def test_few_programs_lack_a_fixture():
    missing = {
        p["id"]: p["skip_reason"]
        for p in PROGRAMS
        if p["benefit"] and p["fixture"] is None
    }
    assert len(missing) <= MAX_PROGRAMS_WITHOUT_FIXTURE, (
        f"{len(missing)} programs have no eligible YAML fixture, so their "
        f"invariant tests skip: {missing}"
    )


def test_every_program_input_is_recognized():
    programs = [p for p in PROGRAMS if p["benefit"]]
    without = {
        role: {p["id"] for p in programs if not p[role]} for role in PROGRAMS_WITHOUT
    }
    assert without == PROGRAMS_WITHOUT, (
        "Programs lacking each input changed; check for an input under a new "
        f"name. Found {without}, expected {PROGRAMS_WITHOUT}."
    )
    unrecognized = {
        p["id"]: p["unrecognized_quarter_inputs"]
        for p in programs
        if p["unrecognized_quarter_inputs"]
    }
    assert not unrecognized, (
        "test_zero_high_quarter_wages_pay_nothing leaves these quarter-wage "
        "inputs positive; add their suffix to "
        f"HIGH_QUARTER_SUFFIXES or OTHER_QUARTER_SUFFIXES: {unrecognized}"
    )
    with_high_quarter = {p["id"] for p in programs if p["high_quarter"]}
    stale = set(KNOWN_HIGH_QUARTER_DEFECTS) - with_high_quarter
    assert not stale, f"KNOWN_HIGH_QUARTER_DEFECTS names unknown programs: {stale}"


@pytest.mark.parametrize("program", programs_with("benefit"))
def test_fixture_reproduces_its_yaml_benefit(program, tax_benefit_system):
    fixture = require_fixture(program)
    [benefit] = calculate(tax_benefit_system, program, [program["benefit"]])
    assert benefit == pytest.approx(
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
    [benefit] = calculate(
        tax_benefit_system,
        program,
        [program["benefit"]],
        **{program["eligibility"]: False},
    )
    assert benefit == pytest.approx(0, abs=TOLERANCE)


@pytest.mark.parametrize(
    "program", programs_with("high_quarter", KNOWN_HIGH_QUARTER_DEFECTS)
)
def test_zero_high_quarter_wages_pay_nothing(program, tax_benefit_system):
    """Every quarter-wage input drops to zero. Base-period wages and quarter
    counts stay as the fixture sets them, then rise to a high amount, so a
    route that needs more base-period wages is checked too. Weekly earnings
    drop to zero, so a fixture's partial earnings cannot hide a full weekly
    benefit."""
    fixture = require_fixture(program)
    assert any(fixture["inputs"].get(name) for name in program["base_period"]), (
        f"{fixture['file']}: {fixture['case']} sets no positive "
        f"{program['base_period']}, so it cannot test zero quarter wages."
    )
    zeroed = program["high_quarter"] + program["other_quarters"]
    changes = {name: 0 for name in zeroed}
    if program["weekly_earnings"]:
        changes[program["weekly_earnings"]] = 0
    high = {name: HIGH_BASE_PERIOD_WAGES for name in program["base_period"]}
    paid = {}
    for label, base_period in (("fixture", {}), ("high", high)):
        [benefit] = calculate(
            tax_benefit_system,
            program,
            [program["benefit"]],
            **{**changes, **base_period},
        )
        paid[f"{label} base-period wages"] = benefit
    assert all(b == pytest.approx(0, abs=TOLERANCE) for b in paid.values()), (
        f"{program['benefit']} pays {paid} with zero {zeroed}."
    )


@pytest.mark.parametrize("program", programs_with("weekly_earnings"))
def test_weekly_earnings_never_raise_or_negate_the_benefit(program, tax_benefit_system):
    require_fixture(program)
    names = [program["benefit"]]
    if program["weekly_payable"]:
        names.append(program["weekly_payable"])
    partial = PARTIAL_BENEFIT_INPUTS.get(program["id"], {})
    series = {name: {} for name in names}
    for earnings in WEEKLY_EARNINGS:
        values = calculate(
            tax_benefit_system,
            program,
            names,
            **{**partial, program["weekly_earnings"]: earnings},
        )
        for name, value in zip(names, values):
            series[name][earnings] = value
    problems = {}
    for name, by_earnings in series.items():
        negative = [e for e, value in by_earnings.items() if value < -TOLERANCE]
        rises = [
            (lower, higher)
            for lower, higher in zip(WEEKLY_EARNINGS, WEEKLY_EARNINGS[1:])
            if by_earnings[higher] > by_earnings[lower] + TOLERANCE
        ]
        if negative or rises:
            problems[name] = dict(
                by_earnings=by_earnings, negative_at=negative, rises_between=rises
            )
    assert not problems, f"By {program['weekly_earnings']}: {problems}"


@pytest.mark.parametrize("program", programs_with("maximum"))
def test_annual_benefit_stays_within_the_maximum_benefit_amount(
    program, tax_benefit_system
):
    fixture = require_fixture(program)
    # Some states pay dependents' allowances outside the cap.
    no_dependents = {
        name: False if isinstance(value, bool) else 0
        for name, value in fixture["inputs"].items()
        if name.startswith(program["benefit"] + "_") and "dependent" in name
    }
    benefit, maximum = calculate(
        tax_benefit_system,
        program,
        [program["benefit"], program["maximum"]],
        **{**no_dependents, program["weeks"]: FULL_YEAR_WEEKS},
    )
    assert benefit <= maximum + TOLERANCE, (
        f"{program['benefit']} pays {benefit} over {FULL_YEAR_WEEKS} weeks, "
        f"above its {program['maximum']} of {maximum}."
    )
