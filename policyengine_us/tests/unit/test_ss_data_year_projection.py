"""Data-year projection of reported retirement benefits: what YAML cannot test.

The YAML cases in tests/policy/baseline/gov/ssa/ss check projected amounts
against an independent calculation,
tests/microsimulation/test_ss_stage1_contract.py checks the input contract,
and tests/microsimulation/test_ss_data_year_projection_datasets.py checks
the dataset routes. These tests check what none of those can:

- Under current law, the forward claiming factor built from the full
  retirement age and delayed-credit parameters equals the statutory factor
  that converts the data-year amount. That equality makes the projection
  return the reported amount in its data year for every cohort and claim
  age, not just those the YAML cases cover. It reads two parameter files,
  not the model.
- The switch is off at every date, so no year projects by default.
- A record's result does not depend on another person's inputs.
- The benefit levers read their inputs in one order with either switch
  setting, so a reform's ``requires_computation_after`` holds as on main.
- In every scoring year the switch accepts, the projection and the COLA
  lever read the same COLA schedule.
"""

from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from policyengine_core.parameters import load_parameter_file

from policyengine_us.tools.social_security.data_year_projection import (
    data_year_claiming_factor,
    parameter_claiming_factor,
)

PARAMETERS = Path(__file__).resolve().parents[2] / "parameters"
SOCIAL_SECURITY = PARAMETERS / "gov" / "ssa" / "social_security"


def test_parameter_claiming_factor_matches_the_statutory_factor():
    fra = load_parameter_file(
        str(SOCIAL_SECURITY / "full_retirement_age_by_birth_year.yaml"),
        "full_retirement_age_by_birth_year",
    )("2029-01-01")
    credits = load_parameter_file(
        str(
            SOCIAL_SECURITY
            / "retirement_age_adjustment"
            / "delayed_retirement"
            / "credit_rates.yaml"
        ),
        "credit_rates",
    )("2029-01-01")
    checked = 0
    for cohort in range(1921, 1981):
        for claim_months in range(744, 841):
            expected = data_year_claiming_factor(cohort + 62, claim_months)
            actual = parameter_claiming_factor(
                fra.calc(cohort), credits.calc(cohort), claim_months
            )
            assert isinstance(actual, Fraction)
            assert actual == expected, (cohort, claim_months)
            checked += 1
    assert checked == 60 * 97


SWITCH_FILE = (
    PARAMETERS
    / "gov"
    / "simulation"
    / ("project_reported_social_security_retirement.yaml")
)


def test_the_projection_switch_is_off_at_every_date():
    switch = load_parameter_file(str(SWITCH_FILE), "switch")
    assert switch.values_list
    assert not any(entry.value for entry in switch.values_list)


def test_the_switch_is_not_read_where_no_date_can_hold_the_period():
    """No parameter has a value on a day no date can hold, and main reads
    none there, so the switch reads as off without a read."""
    from types import SimpleNamespace

    from policyengine_us.tools.social_security.stage1_gate import projection_on

    def unreadable(period):
        raise AssertionError(f"read the parameters for {period}")

    assert not projection_on(unreadable, 10_000)
    assert not projection_on(unreadable, 0)
    switch = SimpleNamespace(project_reported_social_security_retirement=True)
    tree = SimpleNamespace(gov=SimpleNamespace(simulation=switch))
    assert projection_on(lambda period: tree, 9_999)
    assert projection_on(lambda period: tree, "day:9999-12-31:2")


def test_a_switch_change_counts_off_january_1_where_the_value_changes():
    """In every calendar year a request covers, a date other than January 1
    that changes the switch's value; a date that keeps it is no change, and
    a tree without the switch has none."""
    from types import SimpleNamespace

    from policyengine_core.parameters import Parameter

    from policyengine_us.tools.social_security.stage1_gate import (
        switch_change_after_january_1 as change,
    )

    def simulation(*dates, node=True):
        # A core parameter, read with core's own lookup.
        switch = Parameter("switch", dict(dates))
        held = SimpleNamespace(project_reported_social_security_retirement=switch)
        tree = SimpleNamespace(
            gov=SimpleNamespace(simulation=held if node else SimpleNamespace())
        )
        return SimpleNamespace(tax_benefit_system=SimpleNamespace(parameters=tree))

    off = ("0000-01-01", False)
    july = simulation(off, ("2029-07-01", True), ("2101-01-01", False))
    for period in (
        2029,
        "2029-07",
        "2029-01",
        "year:2028:2",
        "year:2029:2",
        "month:2028-12:2",
    ):
        assert change(july, period) == "2029-07-01", period
    for period in (2028, 2030, "2028-12", 10_000, 0):
        assert change(july, period) is None, period
    july_off = simulation(off, ("2024-01-01", True), ("2029-07-01", False))
    assert change(july_off, 2029) == "2029-07-01"
    january = simulation(off, ("2029-01-01", True), ("2101-01-01", False))
    assert change(january, "year:2028:3") is None
    kept = simulation(
        off, ("2029-01-01", True), ("2029-07-01", True), ("2101-01-01", False)
    )
    assert change(kept, 2029) is None
    assert change(simulation(off, ("2029-07-01", False)), 2029) is None
    late = simulation(off, ("9999-07-01", True))
    assert change(late, "day:9999-12-31:2") == "9999-07-01"
    assert change(late, "year:9999:2") == "9999-07-01"
    assert change(simulation(node=False), 2029) is None
    bare = SimpleNamespace(
        tax_benefit_system=SimpleNamespace(parameters=SimpleNamespace(gov=None))
    )
    assert change(bare, 2029) is None


def test_a_switch_change_counts_only_in_years_a_period_reaches():
    """A period of a unit core does not define, or of a size other than a
    whole number from one, reaches no calendar year the scan can bound, so a
    change in any year is none for it, whatever core's last day for it. A
    period too long to end by 9999 is scanned through 9999 without core's
    last-day arithmetic, which counts months one at a time. The scan
    computes only a plain copy's dates: a whole float size counts as its
    whole number, and a size's own arithmetic, or a period's own last day,
    never runs."""
    from types import SimpleNamespace

    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import Instant, Period

    from policyengine_us.tools.social_security.stage1_gate import (
        switch_change_after_january_1 as change,
    )

    class LastDayRead(RuntimeError):
        pass

    class Unended(Period):
        """A period whose last day the scan must not compute."""

        @property
        def stop(self):
            raise LastDayRead(f"the scan computed the last day of {tuple(self)}")

    class Tripwire:
        def __gt__(self, other):
            raise LastDayRead("the scan ran a size's own addition")

    class Size(int):
        """A whole number whose own addition the scan must not run."""

        def __radd__(self, other):
            return Tripwire()

    switch = Parameter(
        "switch",
        {"0000-01-01": False, "2029-07-01": True, "5000-07-01": False},
    )
    held = SimpleNamespace(project_reported_social_security_retirement=switch)
    simulation = SimpleNamespace(
        tax_benefit_system=SimpleNamespace(
            parameters=SimpleNamespace(gov=SimpleNamespace(simulation=held))
        )
    )
    unbounded = {
        "a week": ("week", (2028, 1, 1), 1),
        "a quarter": ("quarter", (2028, 1, 1), 1),
        "no months": ("month", (2029, 8, 1), 0),
        "no days": ("day", (2029, 8, 1), 0),
        "no years": ("year", (2029, 1, 1), 0),
        "minus one month": ("month", (2028, 1, 1), -1),
        "an infinite number of months": ("month", (2030, 1, 1), float("inf")),
        "a month and a half": ("month", (2030, 1, 1), 1.5),
        "a size that is not a number": ("year", (2030, 1, 1), "1"),
        "a unit that is not a string": (1, (2030, 1, 1), 1),
    }
    for case, (unit, start, size) in unbounded.items():
        assert change(simulation, Unended((unit, Instant(start), size))) is None, case
    for unit in ("year", "month", "day"):
        long = Unended((unit, Instant((2030, 1, 1)), 10**15))
        assert change(simulation, long) == "5000-07-01", unit
    assert change(simulation, "month:2029-08:1") == "2029-07-01"
    two_days = Unended(("day", Instant((2028, 12, 31)), 2.0))
    assert change(simulation, two_days) == "2029-07-01"
    two_months = Period(("month", Instant((2029, 1, 1)), Size(2)))
    assert change(simulation, two_months) == "2029-07-01"


def test_every_variable_that_reads_the_switch_is_checked_for_a_change():
    """Outside the gate and the hook, only variables in ``SWITCH_READERS``
    read the switch (through a gate function under any name it is imported
    as, or by attribute, name or path), so the hook checks every formula
    that reads it for a change off January 1. In the gate, only its four
    functions read it; in the hook, only the two steps that the wrapped
    ``calculate`` and the wrapper of ``calculate_divide`` and
    ``calculate_add`` share, and its read of the switch at a period's start;
    the projection names it in a module constant its messages use."""
    import ast

    from policyengine_us.tools.social_security.stage1_gate import SWITCH_READERS

    package = PARAMETERS.parent
    name = "project_reported_social_security_retirement"
    gate = (
        "projection_on",
        "projection_on_at_start",
        "switch_change_after_january_1",
        "switch_ever_on",
    )
    named = (name, f"gov.simulation.{name}")
    variables, modules = set(), {}

    def reads(tree, aliases):
        """Each read, with the function it is in."""
        stack = [(tree, "<module>")]
        while stack:
            node, function = stack.pop()
            for child in ast.iter_child_nodes(node):
                inner = (
                    child.name
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    else function
                )
                callee = isinstance(child, ast.Call) and getattr(
                    child.func, "id", getattr(child.func, "attr", None)
                )
                if (
                    callee in aliases
                    or (isinstance(child, ast.Attribute) and child.attr == name)
                    or (isinstance(child, ast.Constant) and child.value in named)
                ):
                    yield inner
                stack.append((child, inner))

    for path in package.rglob("*.py"):
        relative = path.relative_to(package)
        if relative.parts[0] == "tests":
            continue
        text = path.read_text()
        if not any(word in text for word in (*gate, name)):
            continue
        tree = ast.parse(text)
        aliases = set(gate) | {
            alias.asname
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
            if alias.name in gate and alias.asname
        }
        functions = set(reads(tree, aliases))
        if not functions:
            continue
        if relative.parts[0] == "variables":
            variables.add(path.stem)
        else:
            modules[relative.as_posix()] = functions
    assert variables == SWITCH_READERS
    assert modules == {
        "tools/social_security/stage1_gate.py": set(gate),
        "tools/social_security_inputs.py": {
            "_check_or_pass",
            "_examined",
            "_on_at_start",
        },
        "tools/social_security/data_year_projection.py": {"<module>"},
    }


def switch_on():
    from policyengine_core.reforms import Reform

    return Reform.from_dict(
        {
            "gov.simulation.project_reported_social_security_retirement": {
                "2024-01-01.2100-12-31": True
            }
        },
        country_id="us",
    )


@pytest.fixture(scope="module")
def switched_system():
    """One system with the switch on, shared by this file's household
    situations and released after them. It is derived from the shared
    default system when that gives the same result, as simulations do."""
    from policyengine_us.system import CountryTaxBenefitSystem, system

    if system.can_derive_reform_systems():
        return system.derive_reform_system(switch_on())
    return CountryTaxBenefitSystem(reform=switch_on())


def situation(people):
    return {
        "people": {
            name: {"age": {2029: 70}, **inputs} for name, inputs in people.items()
        },
        "households": {"h": {"members": list(people)}},
    }


def test_another_persons_age_input_does_not_change_a_record(switched_system):
    """Ages in the data year come from the record's own data-year age, never
    from age inputs for d: there, a person without one would read the default
    age (40) that another person's input fills in, and 40 lies between 62 in
    2045 and 21 years earlier."""
    from policyengine_us import Simulation

    record = {
        "age": {2045: 62},
        "social_security_retirement_data_year": {2045: 2024},
        "social_security_retirement_data_year_reported": {2045: 20_000},
    }
    amounts = []
    for people in (
        {"p": record},
        {"p": record, "q": {"age": {2024: 30, 2045: 51}}},
    ):
        simulation = Simulation(
            situation=situation(people), tax_benefit_system=switched_system
        )
        assert simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2045
        )[0]
        amounts.append(simulation.calculate("social_security_retirement", 2045)[0])
    assert amounts[0] > 0
    assert amounts[1] == pytest.approx(amounts[0], abs=0.01)


class _RecordingPerson:
    """Records the variables a formula reads, in order, and answers each with
    an array for two records on the reported route."""

    def __init__(self):
        self.reads = []

    def __call__(self, name, period):
        from policyengine_us.tools.social_security_benefit_levers import (
            SocialSecurityBenefitSource,
        )

        self.reads.append(name)
        if name.endswith("_source"):
            return np.array([SocialSecurityBenefitSource.reported] * 2, dtype=object)
        if name.endswith("_projected_from_data_year"):
            return np.array([True, False])
        return np.full(2, 2.0)


def _switch_parameters(on):
    from types import SimpleNamespace

    def parameters(period):
        return SimpleNamespace(
            gov=SimpleNamespace(
                simulation=SimpleNamespace(
                    project_reported_social_security_retirement=on
                )
            )
        )

    return parameters


def _lever_reads(component, extra=()):
    prefix = f"social_security_{component}"
    return [
        f"{prefix}_base",
        f"{prefix}_source",
        f"{prefix}_joint_cola_factor",
        f"{prefix}_pia_ratio_factor",
        *extra,
        "social_security_across_the_board_factor",
        f"{prefix}_payable_factor",
    ]


@pytest.mark.parametrize("component", ["survivors", "dependents", "disability"])
def test_the_benefit_levers_read_their_inputs_in_one_order(component):
    """Every benefit reads its base, source, joint COLA factor and PIA-ratio
    factor in that order, so a reform's ``requires_computation_after`` on any
    of them holds as it does without the data-year projection."""
    from policyengine_us.tools.social_security_benefit_levers import (
        benefit_with_levers,
    )

    person = _RecordingPerson()
    benefit_with_levers(person, 2026, component)
    assert person.reads == _lever_reads(component)


@pytest.mark.parametrize("switch", [False, True])
def test_the_retirement_benefit_reads_its_inputs_in_the_same_order(switch):
    """With the switch off, the retirement benefit reads what the others
    read, in the same order. With it on, it reads whether each record is
    projected right after the PIA-ratio factor, and applies the factor only
    to records that are not: 2 x 2 x 2 x 2 x 2 for the second record, and one
    factor less for the first."""
    from policyengine_us.variables.gov.ssa.ss.social_security_retirement import (
        social_security_retirement,
    )

    person = _RecordingPerson()
    benefit = social_security_retirement.formula(
        person, 2026, _switch_parameters(switch)
    )
    extra = ("social_security_retirement_projected_from_data_year",) if switch else ()
    assert person.reads == _lever_reads("retirement", extra)
    assert list(benefit) == ([16.0, 32.0] if switch else [32.0, 32.0])


def test_the_projection_and_the_cola_lever_read_one_schedule():
    """For each scoring year t from 2001 through 2100, the COLAs paid from
    1984 through t: the same payment months both ways, each at the rate the
    projection values at December of t equal to the lever's rate. In 2000 the
    projection values the December 1999 COLA at the 2.4 percent first paid
    and the lever at the corrected 2.5 percent, which is why the scoring
    years start in 2001."""
    from policyengine_us.system import system
    from policyengine_us.tools.social_security.cola import read_parameter_events
    from policyengine_us.tools.social_security.data_year_projection import (
        FIRST_SCORING_YEAR,
        LAST_SCORING_YEAR,
    )
    from policyengine_us.tools.social_security_benefit_levers import cola_events

    parameters = system.parameters

    def schedules(t):
        projection = {
            (int(event.payment_month[:4]), int(event.payment_month[5:])): float(
                event.rate_at_valuation(f"{t}-12")
            )
            for event in read_parameter_events(parameters, t)
            if 1984 <= int(event.payment_month[:4]) <= t
        }
        lever = {
            (event["payment_year"], event["payment_month"]): event["rate"]
            for event in cola_events(parameters, t)
            if event["payment_year"] >= 1984
        }
        return projection, lever

    assert (FIRST_SCORING_YEAR, LAST_SCORING_YEAR) == (2001, 2100)
    for t in range(FIRST_SCORING_YEAR, LAST_SCORING_YEAR + 1):
        projection, lever = schedules(t)
        assert projection.keys() == lever.keys(), t
        for month, rate in projection.items():
            assert rate == pytest.approx(lever[month], abs=1e-12), (t, month)
    projection, lever = schedules(2000)
    assert (projection[2000, 1], lever[2000, 1]) == pytest.approx((0.024, 0.025))
