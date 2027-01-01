"""The ceilings that the employer payroll tax response and the owners' draw
option read are the cap of the run's current-law side.

Current law's payroll cap grows on the run's own wage index: a reform that
writes ``gov.ssa.nawi``, which is marked ``index_parameter: true``, reaches
the current-law side, and a reform to the cap itself doesn't. Each ceiling is
read through its reader's own code: the owners' draw room of a person with no
covered earnings, and the taxable maximum of the current-law schedule that the
employer payroll tax response builds (``employer_cost_schedules``).

Cost: each of the three runs builds one simulation of two people, whose
current-law side core builds once for the Trustees runs.
"""

from fractions import Fraction

import pytest
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.reforms.ssa import (
    apply_trustees_2025_economic_assumptions,
    trustees_2026_economic_assumptions_reform,
)
from policyengine_us.system import system

NAWI = "gov.ssa.nawi"
CAP = "gov.irs.payroll.social_security.cap"
LAST_YEAR = 2100
YEARS = (2027, 2030, 2035, 2045, 2060, 2080, LAST_YEAR)
POLICY_CAP = 10_000_000
EMPLOYER_RESPONSE = "employer_payroll_tax_fixed_employer_cost_change"


def _value(tree, path, year):
    return get_parameter(tree, path)(f"{year}-01-01")


def _statutory_cap(tree):
    """42 U.S.C. 430(b) on the run's own wage index: the 1994 base of $60,600
    times NAWI two years before over NAWI 1992, to the nearest $300 with
    halves up, and never below the year before. The published amounts stand
    through 2027."""
    law = get_parameter(system.parameters, CAP)
    caps = {year: law(f"{year}-01-01") for year in range(1937, 2028)}
    nawi_1992 = Fraction(repr(_value(tree, NAWI, 1992)))
    for year in range(2028, LAST_YEAR + 1):
        nawi = Fraction(repr(_value(tree, NAWI, year - 2)))
        units = 60_600 * nawi / nawi_1992 / 300
        rounded = int(units + Fraction(1, 2)) * 300
        caps[year] = max(caps[year - 1], rounded)
    return caps


# A policy that raises the cap from 2027, and switches the owners' draw on.
CAP_POLICY_WITH_OWNERS_DRAW = Reform.from_dict(
    {
        CAP: {"2027-01-01.2100-12-31": POLICY_CAP},
        "gov.contrib.ssa.owners_draw.in_effect": {"2027-01-01.2100-12-31": True},
    },
    country_id="us",
)


class trustees_2025_economic_assumptions_reform(Reform):
    """The 2025 Trustees' wage and income paths, which policyengine-us
    applies through ``apply_trustees_2025_economic_assumptions``."""

    def apply(self):
        def modify_parameters(parameters):
            apply_trustees_2025_economic_assumptions(parameters)
            return parameters

        self.modify_parameters(modify_parameters)


# The 2060 cap of each run's current-law side (policyengine-us be17e291,
# 2026-12-18).
RUNS = {
    "no assumption": (None, 558_600),
    "2025 Trustees": (trustees_2025_economic_assumptions_reform, 607_500),
    "2026 Trustees": (trustees_2026_economic_assumptions_reform, 654_900),
}


def _situation():
    """A person with no earnings, whose owners' draw room is the whole
    ceiling, and a Texas worker, whose pay the employer response changes."""
    people = {
        "no_earnings": {"age": {year: 40 for year in YEARS}},
        "worker": {
            "age": {year: 40 for year in YEARS},
            "employment_income": {year: 100_000 for year in YEARS},
        },
    }
    units = {
        name: {"members": [person]}
        for name, person in (("first", "no_earnings"), ("second", "worker"))
    }
    return {
        "people": people,
        **{entity: units for entity in ("tax_units", "spm_units", "families")},
        "marital_units": units,
        "households": {
            name: {**unit, "state_code": {year: "TX" for year in YEARS}}
            for name, unit in units.items()
        },
    }


@pytest.mark.parametrize("run", RUNS)
def test_ceilings_in_each_run(run, monkeypatch):
    """Both ceilings are the law's cap grown on the run's wage index, in every
    year, and the policy's cap moves neither."""
    assumption, pin_2060 = RUNS[run]
    reform = (
        CAP_POLICY_WITH_OWNERS_DRAW
        if assumption is None
        else (assumption, CAP_POLICY_WITH_OWNERS_DRAW)
    )
    current_law_schedules = {}
    # Core loads each variable file as a module of its own, so the function
    # is replaced where the formula looks it up.
    (formula,) = system.variables[EMPLOYER_RESPONSE].formulas.values()
    build_schedules = formula.__globals__["employer_cost_schedules"]

    def recording_schedules(current_law_system, reform_system, period, state_code):
        schedules = build_schedules(
            current_law_system, reform_system, period, state_code
        )
        current_law_schedules[period.start.year] = schedules[0]
        return schedules

    monkeypatch.setitem(
        formula.__globals__, "employer_cost_schedules", recording_schedules
    )
    simulation = Simulation(situation=_situation(), reform=reform)
    expected = _statutory_cap(simulation.tax_benefit_system.parameters)
    assert expected[2060] == pin_2060
    for year in YEARS:
        assert _value(simulation.tax_benefit_system.parameters, CAP, year) == (
            POLICY_CAP
        )
        room = simulation.calculate("owners_draw_oasdi_room", year)
        assert room[0] == expected[year], ("owners' draw", year)
        simulation.calculate(EMPLOYER_RESPONSE, year)
        assert current_law_schedules[year].taxable_maximum == expected[year], (
            "employer payroll tax response",
            year,
        )
