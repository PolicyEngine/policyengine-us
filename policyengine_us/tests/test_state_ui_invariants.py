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
   quarter, so no claim can exist, whatever the base-period wages say.
3. Partial earnings: the annual benefit is never negative and never rises as
   weekly earnings rise, including at fractional cents.
4. Dollar cap: with 52 weeks claimed, the annual benefit stays within the
   claim's maximum benefit amount. The model allows one claim per benefit
   year, so a year's payments never exceed that claim's maximum.

Programs come from the variable tree: a directory named unemployment_insurance
or unemployment_compensation under gov/states/<st>/<agency>/ holding a
variable <prefix>_monetarily_eligible (or <prefix>_eligible) beside a benefit
variable <prefix>. Each test's input is found by name from that prefix, so
older programs (pa_uc, nj_unemployment_insurance) are covered too, and a test
runs only for the programs that have its input.

Each program's eligible household comes from its own YAML tests: the first
case that expects a positive benefit, sets no variable its program computes,
and describes one person. A flat input mapping wins over a one-person
people/households structure, which some states use for every case. The
discovery code reads files with os and yaml only, so a script can run it
without the model to print each state's fixture.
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
WEEKLY_EARNINGS_SUFFIXES = (
    "_gross_weekly_earnings",
    "_weekly_gross_wages",
    "_weekly_earnings",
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


def find_fixture(benefit, directory, computed):
    """(fixture, None) for the program's eligible case, or (None, reason)."""
    if not os.path.isdir(directory):
        return None, f"no YAML tests in {os.path.relpath(directory, PACKAGE)}"
    structured = None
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
            if person is None:
                return fixture, None
            structured = structured or fixture
    if structured is not None:
        return structured, None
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
        weekly_earnings=None,
        maximum=None,
        weeks=SHARED_WEEKS,
        fixture=None,
        skip_reason="no benefit and eligibility variables found",
    )
    if benefit is None:
        return program

    def first(suffixes):
        return next((benefit + s for s in suffixes if benefit + s in names), None)

    computed = {
        name
        for name, source in sources.items()
        if any(marker in source for marker in FORMULA_MARKERS)
    }
    fixture, skip_reason = find_fixture(
        benefit, os.path.join(YAML_TESTS, relative), computed
    )
    program.update(
        high_quarter=[
            benefit + s for s in HIGH_QUARTER_SUFFIXES if benefit + s in names
        ],
        weekly_earnings=first(WEEKLY_EARNINGS_SUFFIXES),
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
PERSON = "person"
WEEKLY_EARNINGS = [0, 25, 59.99, 60.99, 100.5, 150.005, 250, 400, 700, 1_500]
FULL_YEAR_WEEKS = 52
# Annual benefits are float32, so allow a cent of noise.
TOLERANCE = 0.01


def programs_with(role):
    return [
        pytest.param(program, id=program["id"])
        for program in PROGRAMS
        if program["benefit"] and program[role]
    ]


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


@pytest.mark.parametrize("program", programs_with("high_quarter"))
def test_zero_high_quarter_wages_pay_nothing(program, tax_benefit_system):
    """Base-period wages stay positive. Weekly earnings drop to zero, so a
    fixture's partial earnings cannot hide a full weekly benefit."""
    require_fixture(program)
    changes = {name: 0 for name in program["high_quarter"]}
    if program["weekly_earnings"]:
        changes[program["weekly_earnings"]] = 0
    [benefit] = calculate(tax_benefit_system, program, [program["benefit"]], **changes)
    assert benefit == pytest.approx(0, abs=TOLERANCE), (
        f"{program['benefit']} pays {benefit} with zero "
        f"{program['high_quarter']} and positive base-period wages."
    )


@pytest.mark.parametrize("program", programs_with("weekly_earnings"))
def test_weekly_earnings_never_raise_or_negate_the_benefit(program, tax_benefit_system):
    require_fixture(program)
    benefits = [
        calculate(
            tax_benefit_system,
            program,
            [program["benefit"]],
            **{program["weekly_earnings"]: earnings},
        )[0]
        for earnings in WEEKLY_EARNINGS
    ]
    by_earnings = dict(zip(WEEKLY_EARNINGS, benefits))
    negative = {e: b for e, b in by_earnings.items() if b < -TOLERANCE}
    rises = [
        (lower, higher)
        for lower, higher in zip(WEEKLY_EARNINGS, WEEKLY_EARNINGS[1:])
        if by_earnings[higher] > by_earnings[lower] + TOLERANCE
    ]
    assert not negative and not rises, (
        f"{program['benefit']} by {program['weekly_earnings']}: {by_earnings}; "
        f"negative at {sorted(negative)}, rises between {rises}"
    )


@pytest.mark.parametrize("program", programs_with("maximum"))
def test_annual_benefit_stays_within_the_maximum_benefit_amount(
    program, tax_benefit_system
):
    require_fixture(program)
    benefit, maximum = calculate(
        tax_benefit_system,
        program,
        [program["benefit"], program["maximum"]],
        **{program["weeks"]: FULL_YEAR_WEEKS},
    )
    assert benefit <= maximum + TOLERANCE, (
        f"{program['benefit']} pays {benefit} over {FULL_YEAR_WEEKS} weeks, "
        f"above its {program['maximum']} of {maximum}."
    )
