"""Prior-year earnings far past their input.

From 2024, each year's wages are the prior year's value uprated by the SOI
wage series. An abolition ends the chain at Core's default of zero, even if
a stored input exists in that year. Core does not store the default.

With storage on, preserve main's values, stored years on each branch and
results after later inputs wherever its chain completes. At any distance,
annual requests nest at most three wage calculations and monthly requests
at most four, including conversion to a year. A request that worked on
main must still fit on the Python stack inside a larger calculation.

With storage off, match main's one-year reads even when Core's default
limit of ten steps stops the chain. Compare against main in the same
process so a truncated amount never becomes an expected earnings value.

Amounts come from main on Core 3.49.8, requesting years in order for the
stored path beyond the cold spiral limit.
"""

from unittest.mock import patch

import pytest
from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_us import Simulation
from policyengine_us.spm import share_spm_policy

WAGES = 50_000
NAME = "employment_income_last_year"


def _simulation(people, reform=None, system=None):
    members = list(people)
    return Simulation(
        tax_benefit_system=system or Simulation.default_tax_benefit_system_instance,
        situation={
            "people": people,
            "families": {"family": {"members": members}},
            "marital_units": {"marital_unit": {"members": members}},
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {"spm_unit": {"members": members}},
            "households": {"household": {"members": members}},
        },
        reform=reform,
    )


def _adult(wages_by_year, reform=None, system=None):
    return _simulation(
        {"adult": {"age": {"2024": 35}, NAME: wages_by_year}},
        reform=reform,
        system=system,
    )


def _stored_periods(sim):
    holder = sim.get_holder(NAME)
    return {
        p
        for p in holder.get_known_periods(sim.branch_name)
        if holder.get_array(p, sim.branch_name) is not None
    }


def _stored_years(sim):
    return sorted(p.start.year for p in _stored_periods(sim))


def _nesting(nodes):
    return max(
        ((node.name == NAME) + _nesting(node.children) for node in nodes),
        default=0,
    )


@pytest.mark.parametrize(
    "year, expected",
    [
        # Preserve amounts inside and at main's ten-step limit.
        (2030, 65_192.046875),
        (2034, 75_720.484375),
        (2035, 78_521.078125),
        (2045, 112_857.53125),
        (2054, 156_425.875),
        (2080, 401_688.75),
        (2100, 829_759.25),
    ],
)
def test_cold_request_keeps_uprated_prior_year_earnings(year, expected):
    sim = _adult({"2024": WAGES})
    assert sim.calculate(NAME, year)[0] == expected


def test_cold_request_matches_requests_in_order():
    cold = _adult({"2024": WAGES}).calculate(NAME, 2045)[0]
    in_order = _adult({"2024": WAGES})
    for year in range(2024, 2046):
        warm = in_order.calculate(NAME, year)[0]
    assert warm == 112_857.53125
    assert cold == warm


def test_cold_monthly_request():
    sim = _adult({"2024": WAGES})
    assert sim.calculate(NAME, "2045-06")[0] == 9_404.7939453125


def test_cold_request_stores_the_years_from_the_input_on():
    # As on main, stop at the nearest input and store every intervening year.
    sim = _adult({"2030": 80_000})
    sim.calculate(NAME, 2040)
    assert _stored_years(sim) == list(range(2030, 2041))


def test_later_input_leaves_earlier_years_uncalculated():
    # A 2030 input ends the chain for 2040. The first request for 2028
    # should still see a 2024 input supplied afterwards.
    sim = _adult({"2030": 80_000})
    assert sim.calculate(NAME, 2040)[0] == 115_520.8359375
    sim.set_input(NAME, 2024, [WAGES])
    assert sim.calculate(NAME, 2028)[0] == 60_187.80859375


def test_branch_input_replaces_the_years_calculated_after_it():
    # Core uses the intermediate stores to invalidate later years on a branch.
    sim = _adult({"2024": WAGES})
    branch = sim.get_branch("later_input")
    branch.calculate(NAME, 2034)
    branch.set_input(NAME, 2030, [80_000])
    assert _stored_years(branch) == list(range(2024, 2031))
    assert branch.calculate(NAME, 2034)[0] == 92_919.8984375
    assert _stored_years(branch) == list(range(2024, 2035))
    assert _stored_years(sim) == [2024]


def test_cold_request_nests_at_most_three_calculations():
    sim = _adult({"2024": WAGES})
    sim.trace = True
    actual = sim.calculate(NAME, 2100)[0]
    assert _nesting(sim.tracer.trees) <= 3
    assert actual == 829_759.25


def test_cold_monthly_request_nests_at_most_four_calculations():
    sim = _adult({"2024": WAGES})
    sim.trace = True
    actual = sim.calculate(NAME, "2045-06")[0]
    assert _nesting(sim.tracer.trees) <= 4
    assert actual == 9_404.7939453125


class employment_income_last_year(Variable):
    """Main's formula, registered under the same name on a separate system."""

    def formula_2024(person, period, parameters):
        employment_income_target = parameters.calibration.gov.irs.soi.employment_income
        value_last_year = employment_income_target(period.last_year)
        value_year_before_last = employment_income_target(period.last_year.last_year)
        values = person("employment_income_last_year", period.last_year)
        uprating_factor = value_last_year / value_year_before_last
        return values * uprating_factor


@pytest.fixture(scope="module")
def main_system():
    # Only the variable registry needs to differ between the two systems.
    system = share_spm_policy(Simulation.default_tax_benefit_system_instance)
    system.update_variable(employment_income_last_year)
    return system


@pytest.fixture
def without_storage(main_system, monkeypatch):
    def pair(wages, *, trace=False, reform=None, drop=False):
        simulations = []
        for system in (main_system, Simulation.default_tax_benefit_system_instance):
            sim = _adult(wages, reform=reform, system=system)
            sim.trace = trace
            if drop:
                monkeypatch.setattr(sim.get_holder(NAME), "_do_not_store", True)
            else:
                monkeypatch.setattr(sim.tax_benefit_system, "cache_blacklist", [NAME])
                sim.opt_out_cache = True
            simulations.append(sim)
        return simulations

    return pair


def _read(sim, target):
    # Turning tracing on would bypass fast-cache hits. Both tracers expose
    # the open calls, and a fast hit opens no call at all.
    tracer = sim.tracer
    start = tracer.record_calculation_start
    peak = 0

    def record_start(*args, **kwargs):
        nonlocal peak
        start(*args, **kwargs)
        peak = max(peak, sum(frame["name"] == NAME for frame in tracer.stack))

    with patch.object(tracer, "record_calculation_start", record_start):
        value = sim.calculate(NAME, target)[0]
    return value, _stored_periods(sim), peak


def _check_read(simulations, target):
    reference, actual = simulations
    expected = _read(reference, target)
    assert _read(actual, target) == expected


@pytest.mark.parametrize("trace", [False, True])
@pytest.mark.parametrize("target", [2034, 2035, 2036, "2033-06"])
def test_cold_request_without_storage(without_storage, target, trace):
    # Even where both formulas reach the input, extra reads can change depth.
    sims = without_storage({"2024": WAGES}, trace=trace)
    _check_read(sims, target)


def test_holder_drops_wages_without_a_blacklist(without_storage):
    # A holder can also skip storage independently of the simulation option.
    sims = without_storage({"2024": WAGES}, drop=True)
    _check_read(sims, 2035)


@pytest.mark.parametrize("overlap", ["year:2025:2", "year:2025-06:1", None])
def test_root_edits_without_storage(without_storage, overlap):
    # Main reuses 2028 without caching 2025 again before the base changes.
    sims = without_storage({"2024": WAGES})
    _check_read(sims, 2028)
    for sim in sims:
        if overlap is None:
            sim.delete_arrays(NAME, 2025)
        else:
            sim.set_input(NAME, overlap, [3_000])
    _check_read(sims, 2029)
    for sim in sims:
        sim.set_input(NAME, 2024, [80_000])
    for year in (2025, 2026, 2029):
        _check_read(sims, year)


def test_branch_write_without_storage(without_storage):
    # An extra read of 2025 would make the branch clear its fast cache here.
    roots = without_storage({"2024": WAGES, "2027": 80_000})
    branches = [sim.get_branch("later_input") for sim in roots]
    for branch in branches:
        branch.trace = False
        branch.opt_out_cache = True
    _check_read(branches, 2028)
    for branch in branches:
        branch.delete_arrays(NAME, 2027)
    _check_read(branches, 2029)
    for branch in branches:
        branch.set_input(NAME, 2025, [100_000])
    for year in (2029, 2025, 2028):
        _check_read(branches, year)
    assert _stored_periods(roots[0]) == _stored_periods(roots[1])


def test_fast_hit_skips_missing_soi_year_without_storage(without_storage):
    # Main never needs the missing ratio behind the cached 2028 result.
    reform = Reform.from_dict(
        {"calibration.gov.irs.soi.employment_income": {"year:2024:1": None}},
        country_id="us",
    )
    sims = without_storage({"2024": WAGES, "2027": 80_000}, reform=reform)
    _check_read(sims, 2028)
    for sim in sims:
        series = sim.tax_benefit_system.parameters.calibration.gov.irs.soi
        assert series.employment_income(period("2024")) is None
        sim.delete_arrays(NAME, 2027)
    _check_read(sims, 2029)


@pytest.mark.parametrize(
    "abolished, target, missing_series, stored",
    [
        (2025, 2026, False, [2024, 2026]),
        (2026, 2028, False, [2024, 2027, 2028]),
        (2026, 2027, True, [2024, 2027]),
    ],
)
def test_one_year_abolition_stops_prior_wage_reads(
    abolished, target, missing_series, stored
):
    # Preserve main's stopping point even when earlier ratios cannot be read.
    changes = {f"gov.abolitions.{NAME}": {f"year:{abolished}:1": True}}
    if missing_series:
        # The 2027 calculation only needs the series in 2025 and 2026.
        changes["calibration.gov.irs.soi.employment_income"] = {"year:2024:1": None}
    reform = Reform.from_dict(changes, country_id="us")
    sim = _adult({"2024": WAGES}, reform=reform)
    sim.trace = True
    if missing_series:
        parameters = sim.tax_benefit_system.parameters
        series = parameters.calibration.gov.irs.soi.employment_income
        assert series(period("2024")) is None
    assert sim.calculate(NAME, target)[0] == 0
    assert _stored_years(sim) == stored


COLA = "gov.contrib.ssa.benefit_levers.cola.means_test"


def _cola_simulation():
    # Each COLA decision reads the year before's income. Through 2091 that
    # reaches taxable Social Security and the decision before it, and the
    # 2090 income counts last year's wages, so the wage chain starts deep
    # inside a long calculation.
    settings = {
        "enabled": True,
        "scope": 0,
        "first_eligible_year": 2080,
        "effective_year": 2080,
        "effective_month": 12,
        "income_sensitivity": 0,
        "thresholds.single": 100_000,
        "thresholds.joint": 200_000,
    }
    parameters = {
        f"{COLA}.{key}": {"2020-01-01": value} for key, value in settings.items()
    }
    parameters["gov.irs.gross_income.sources"] = {"year:2090:1": [NAME]}
    years = range(2080, 2101)
    adult = {
        "age": {str(year): 63 for year in years},
        "employment_income": {str(year): 30_000 for year in years},
        "social_security_retirement_reported": {str(year): 12_000 for year in years},
        NAME: {"2024": WAGES},
    }
    return _simulation(
        {"adult": adult}, reform=Reform.from_dict(parameters, country_id="us")
    )


def test_cola_means_test_reaches_prior_year_wages_cold():
    variable = "social_security_cola_means_test_withheld"
    cold = _cola_simulation().calculate(variable, 2100)
    in_order = _cola_simulation()
    for year in range(2024, 2101):
        in_order.calculate(NAME, year)
    assert list(cold) == list(in_order.calculate(variable, 2100))
