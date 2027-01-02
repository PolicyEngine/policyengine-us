"""Medicare IRMAA's income lookback fallback and same-year income switch.

The law sets IRMAA on MAGI from two years before the benefit year. When a
household has no entry for that year or earlier, its first input year's MAGI
stands in, deflated to the lookback year (no source before 2015). With no
entries the estimate uses the benefit year. Zero and non-income entries
count, and an array supplied later counts for every household. The switch
gov.simulation.medicare_irmaa_uses_current_year_income sets the charges
from the benefit year's own MAGI instead.

Invariants checked here, for every input drawn:
- the Part B IRMAA amount and the Part D surcharge never fall as MAGI rises;
- both are zero below the first IRMAA threshold and positive from it on;
- the fallback scales MAGI by one positive factor for tax units sharing a
  source year, preserving order and zero;
- provided inputs for the lookback year, or a provided IRMAA MAGI, win;
- the result does not depend on what else was calculated first;
- with the switch on, the charges follow the benefit year's income, so a
  counterfactual earnings change in that year moves them, and with it off a
  known lag income keeps them fixed.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.data.economic_assumptions import DEFAULT_MICRODATA_UPRATING
from policyengine_us.tools.general import earliest_input_year
from policyengine_us.tools.per_capita_uprating import per_capita_path
from policyengine_us.variables.gov.hhs.medicare.eligibility.medicare_irmaa_magi_two_years_prior import (
    LOOKBACK_DEFLATOR,
)
from policyengine_us.variables.household.marginal_tax_rate_helpers import (
    user_set_variables,
)

SYSTEM = CountryTaxBenefitSystem()
SWITCH = "gov.simulation.medicare_irmaa_uses_current_year_income"
SAME_YEAR = Reform.from_dict({SWITCH: {"2015-01-01.2100-12-31": True}}, "us")
FILING_STATUSES = [
    "SINGLE",
    "JOINT",
    "HEAD_OF_HOUSEHOLD",
    "SURVIVING_SPOUSE",
    "SEPARATE",
]
# Years with brackets of their own: CMS's published schedules, 2015-2026.
BRACKET_YEARS = list(range(2015, 2027))
DEFLATOR = SYSTEM.parameters.calibration.gov.cbo.income_by_source.adjusted_gross_income_per_capita


def deflator(lag_year, source_year):
    return DEFLATOR(f"{lag_year}-01-01") / DEFLATOR(f"{source_year}-01-01")


def senior(person_inputs, tax_unit_inputs=None, reform=None):
    return Simulation(
        situation={
            "people": {"person": {**person_inputs}},
            "tax_units": {
                "tax_unit": {"members": ["person"], **(tax_unit_inputs or {})}
            },
            "households": {"household": {"members": ["person"]}},
        },
        reform=reform,
    )


def part_b_irmaa(sim, year):
    return sim.calculate("gross_medicare_part_b_premium", year) - sim.calculate(
        "base_part_b_premium", year
    )


def part_d_irmaa(sim, year):
    return sim.calculate("income_adjusted_part_d_premium_surcharge", year)


# Fallback


def test_deflator_is_the_dataset_extension_index():
    # Deflating runs the single-year dataset extension backward only while
    # both use the same index.
    assert LOOKBACK_DEFLATOR == per_capita_path(DEFAULT_MICRODATA_UPRATING)


def test_household_with_only_prior_year_inputs_pays_irmaa():
    sim = senior({"age": {2024: 66}, "employment_income": {2024: 200_000}})
    assert earliest_input_year(sim) == 2024
    magi = sim.calculate("medicare_irmaa_magi_two_years_prior", 2025)[0]
    assert magi == pytest.approx(200_000 * deflator(2023, 2024), rel=1e-6)
    assert part_b_irmaa(sim, 2025)[0] > 0
    assert part_d_irmaa(sim, 2025)[0] > 0


def test_multi_year_inputs_use_the_fallback_only_before_the_first_year():
    # As in a dataset extended from 2024: inputs for 2024 and 2025.
    sim = senior(
        {
            "age": {2024: 66, 2025: 67},
            "employment_income": {2024: 200_000, 2025: 250_000},
        }
    )

    def lag(year):
        return sim.calculate("medicare_irmaa_magi_two_years_prior", year)[0]

    def tax_year(year):
        return sim.calculate("medicare_irmaa_tax_year_magi", year)[0]

    assert lag(2025) == pytest.approx(tax_year(2024) * deflator(2023, 2024), rel=1e-6)
    assert lag(2026) == pytest.approx(tax_year(2024))
    assert lag(2027) == pytest.approx(tax_year(2025))
    assert tax_year(2025) == pytest.approx(250_000)


def test_fallback_reads_nothing_before_the_first_input_year():
    sim = senior({"age": {2024: 66}, "employment_income": {2024: 200_000}})
    sim.calculate("gross_medicare_part_b_premium", 2025)
    sim.calculate("income_adjusted_part_d_premium_surcharge", 2025)
    for variable in ["adjusted_gross_income", "medicare_irmaa_tax_year_magi"]:
        years = {period.start.year for period in sim.get_known_periods(variable)}
        assert 2023 not in years, variable


@pytest.mark.parametrize(
    "calculated_first",
    [
        [],
        [("adjusted_gross_income", 2023)],
        [("medicare_irmaa_tax_year_magi", 2023)],
        [("income_tax", 2023), ("income_tax", 2021)],
        [("household_net_income", 2026), ("medicare_irmaa_magi", 2027)],
    ],
)
def test_fallback_does_not_depend_on_calculation_order(calculated_first):
    sim = senior({"age": {2024: 66}, "employment_income": {2024: 200_000}})
    for variable, year in calculated_first:
        sim.calculate(variable, year)
    assert earliest_input_year(sim) == 2024
    assert sim.calculate("medicare_irmaa_magi_two_years_prior", 2025)[
        0
    ] == pytest.approx(200_000 * deflator(2023, 2024), rel=1e-6)


@pytest.mark.parametrize(
    "tax_unit_inputs, expected",
    [
        ({"adjusted_gross_income": {2023: 50_000}}, 50_000),
        ({"medicare_irmaa_tax_year_magi": {2023: 60_000}}, 60_000),
        ({"medicare_irmaa_magi_two_years_prior": {2025: 70_000}}, 70_000),
    ],
)
def test_provided_lookback_income_is_authoritative(tax_unit_inputs, expected):
    sim = senior(
        {"age": {2024: 66}, "employment_income": {2024: 500_000}},
        tax_unit_inputs,
    )
    assert sim.calculate("medicare_irmaa_magi", 2025)[0] == pytest.approx(expected)
    assert part_b_irmaa(sim, 2025)[0] == 0


@settings(
    max_examples=10,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    st.lists(
        st.integers(min_value=-50_000, max_value=2_000_000), min_size=2, max_size=12
    ),
    st.sampled_from([2024, 2025]),
)
def test_fallback_scales_every_tax_unit_by_one_positive_factor(incomes, year):
    # Benefit years 2024 and 2025 look back to 2022 and 2023, before the 2024
    # inputs; every tax unit's lag MAGI is its 2024 MAGI times the same factor.
    people, tax_units, households = {}, {}, {}
    for i, income in enumerate(incomes):
        people[f"p{i}"] = {"age": {2024: 70}, "employment_income": {2024: income}}
        tax_units[f"t{i}"] = {"members": [f"p{i}"]}
        households[f"h{i}"] = {"members": [f"p{i}"]}
    sim = Simulation(
        situation={"people": people, "tax_units": tax_units, "households": households}
    )
    source = sim.calculate("medicare_irmaa_tax_year_magi", 2024)
    lag = sim.calculate("medicare_irmaa_magi_two_years_prior", year)
    factor = deflator(year - 2, 2024)
    assert factor > 0
    np.testing.assert_allclose(lag, source * factor, rtol=1e-6, atol=0.05)


# Same-year switch


def test_switch_sets_irmaa_from_the_benefit_years_income():
    person = {"age": {2023: 66}, "employment_income": {2023: 50_000, 2025: 300_000}}
    law = senior(person)
    same_year = senior(person, reform=SAME_YEAR)
    assert law.calculate("medicare_irmaa_magi", 2025)[0] == pytest.approx(50_000)
    assert part_b_irmaa(law, 2025)[0] == 0
    assert same_year.calculate("medicare_irmaa_magi", 2025)[0] == pytest.approx(300_000)
    # 2025 single, 200,001 up to 500,000: $406.90 a month.
    assert part_b_irmaa(same_year, 2025)[0] == pytest.approx(12 * 406.9)
    assert part_d_irmaa(same_year, 2025)[0] == pytest.approx(12 * 78.6)


def test_switch_ignores_a_provided_lag_magi():
    sim = senior(
        {"age": {2025: 66}, "employment_income": {2025: 300_000}},
        {"medicare_irmaa_magi_two_years_prior": {2025: 0}},
        reform=SAME_YEAR,
    )
    assert sim.calculate("medicare_irmaa_magi", 2025)[0] == pytest.approx(300_000)


def test_switch_does_not_deflate_benefit_year_income():
    # Inputs only for 2024: the same-year MAGI is 2025 income carried forward
    # from 2024, not the fallback's deflated 2024 income.
    sim = senior(
        {"age": {2024: 66}, "employment_income": {2024: 200_000}}, reform=SAME_YEAR
    )
    assert sim.calculate("medicare_irmaa_magi", 2025)[0] == pytest.approx(
        sim.calculate("medicare_irmaa_tax_year_magi", 2025)[0]
    )


def bump_earnings(sim, year, delta):
    """The earnings change marginal_tax_rate makes, in a branch of ``sim``."""
    branch = sim.get_branch("irmaa_bump")
    inputs = user_set_variables(sim)
    for variable in sim.tax_benefit_system.variables:
        if variable not in inputs or variable == "employment_income":
            branch.delete_arrays(variable)
    branch.set_input(
        "employment_income", year, sim.calculate("employment_income", year) + delta
    )
    return branch


@pytest.mark.parametrize("same_year", [False, True])
def test_counterfactual_earnings_move_irmaa_only_with_the_switch(same_year):
    # The 2023 MAGI is known, so under the law the 2025 charge is fixed; 2025
    # earnings of 199,500 sit just under the 200,001 threshold. The lag MAGI
    # is provided directly: a marginal tax rate branch keeps it, whereas it
    # drops the earnings inputs of years other than the one it changes.
    sim = senior(
        {"age": {2025: 66}, "employment_income": {2025: 199_500}},
        {"medicare_irmaa_magi_two_years_prior": {2025: 150_000}},
        reform=SAME_YEAR if same_year else None,
    )
    before = sim.calculate("gross_medicare_part_b_premium", 2025)[0]
    branch = bump_earnings(sim, 2025, 1_000)
    after = branch.calculate("gross_medicare_part_b_premium", 2025)[0]
    if same_year:
        # 167,001 up to 200,001 is $295.90 a month; above it, $406.90.
        assert after - before == pytest.approx(12 * (406.9 - 295.9))
    else:
        # 133,001 up to 167,001: $185 a month on the $185 standard premium.
        assert before == pytest.approx(12 * (185 + 185))
        assert after == pytest.approx(before)


def test_one_year_household_irmaa_moves_with_that_years_income():
    # Intended: with inputs only for the benefit year, the income two years
    # prior is imputed from that year's income, so a counterfactual earnings
    # change moves the charges even with the switch off. 2026 earnings of
    # 120,500 deflate to 108,653, under the 109,001 threshold; 121,500 deflate
    # to 109,555, over it.
    sim = senior(
        {"age": {2026: 66}, "employment_income": {2026: 120_500}},
    )
    factor = deflator(2024, 2026)
    assert sim.calculate("medicare_irmaa_magi", 2026)[0] == pytest.approx(
        120_500 * factor, rel=1e-6
    )
    before = sim.calculate("gross_medicare_part_b_premium", 2026)[0]
    branch = bump_earnings(sim, 2026, 1_000)
    after = branch.calculate("gross_medicare_part_b_premium", 2026)[0]
    # 2026 single, 109,001 up to 137,001: $81.20 a month.
    assert after - before == pytest.approx(12 * 81.2)


def test_earliest_input_year_skips_variables_the_system_no_longer_has():
    sim = senior(
        {
            "age": {2024: 66},
            "employment_income": {2024: 200_000},
            "tax_exempt_interest_income": {2023: 5},
        }
    )
    assert earliest_input_year(sim) == 2023
    # A reform that removes a variable leaves its recorded input keys behind.
    sim.tax_benefit_system.variables.pop("tax_exempt_interest_income")
    assert earliest_input_year(sim) == 2024


def test_earliest_input_year_skips_neutralized_variables():
    # A neutralized variable reads as its default, so its input is never used:
    # its 2023 input must not turn the 2025 fallback off.
    sim = senior(
        {
            "age": {2024: 66},
            "employment_income": {2024: 200_000},
            "tax_exempt_interest_income": {2023: 5},
        }
    )
    sim.tax_benefit_system.neutralize_variable("tax_exempt_interest_income")
    assert earliest_input_year(sim) == 2024
    assert sim.calculate("medicare_irmaa_magi_two_years_prior", 2025)[
        0
    ] == pytest.approx(200_000 * deflator(2023, 2024), rel=1e-6)


# Bracket properties


def irmaa_by_magi(magis, filing_status, year):
    people, tax_units, households = {}, {}, {}
    for i, magi in enumerate(magis):
        people[f"p{i}"] = {
            "age": {year: 70},
            "is_medicare_eligible": {year: True},
            "medicare_enrolled": {year: True},
        }
        tax_units[f"t{i}"] = {
            "members": [f"p{i}"],
            "filing_status": {year: filing_status},
            "medicare_irmaa_magi": {year: magi},
        }
        households[f"h{i}"] = {"members": [f"p{i}"]}
    sim = Simulation(
        situation={"people": people, "tax_units": tax_units, "households": households}
    )
    return part_b_irmaa(sim, year), part_d_irmaa(sim, year)


def first_threshold(part, filing_status, year):
    scale = getattr(
        getattr(SYSTEM.parameters(f"{year}-01-01").gov.hhs.medicare, part).irmaa,
        filing_status.lower(),
    )
    return scale.thresholds[1]


@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    st.lists(
        st.floats(min_value=-1e6, max_value=3e6, width=32),
        min_size=2,
        max_size=15,
    ),
    st.sampled_from(FILING_STATUSES),
    st.sampled_from(BRACKET_YEARS),
)
def test_surcharges_never_fall_as_magi_rises(magis, filing_status, year):
    magis = sorted(magis)
    part_b, part_d = irmaa_by_magi(magis, filing_status, year)
    assert np.all(np.diff(part_b) >= 0)
    assert np.all(np.diff(part_d) >= 0)


@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    st.data(),
    st.sampled_from(FILING_STATUSES),
    st.sampled_from(BRACKET_YEARS),
)
def test_surcharges_are_zero_below_the_first_threshold(data, filing_status, year):
    # MAGI is stored as float32, so draw values it can hold: 106,000.996 would
    # be stored as the 106,001 threshold itself.
    threshold = first_threshold("part_b", filing_status, year)
    assert threshold == first_threshold("part_d", filing_status, year)
    below = data.draw(
        st.lists(
            st.floats(min_value=-1e6, max_value=threshold, exclude_max=True, width=32),
            min_size=1,
            max_size=10,
        )
    )
    above = data.draw(
        st.lists(
            st.floats(min_value=threshold, max_value=5e6, width=32),
            min_size=1,
            max_size=10,
        )
    )
    part_b, part_d = irmaa_by_magi(below + above, filing_status, year)
    n = len(below)
    assert np.all(part_b[:n] == 0) and np.all(part_d[:n] == 0)
    assert np.all(part_b[n:] > 0) and np.all(part_d[n:] > 0)


def worker_returns(wages, child=None, earlier_age=False, zero=None):
    people, units, homes = {}, {}, {}
    for i, (year, amount) in enumerate(wages):
        key = f"worker{i}"
        people[key] = {
            "age": {2026: 70},
            "employment_income": {year: amount},
            "is_medicare_eligible": {2026: True},
            "medicare_part_d_enrolled": {2026: True},
        }
        units[key] = {"members": [key], "filing_status": {2026: "SINGLE"}}
        homes[key] = {"members": [key], "state_code": {2026: "IN"}}
    if earlier_age:
        people["worker0"]["age"][2024] = 68
    if zero:
        name, year = zero
        units["worker0"][name] = {year: 0}
    if child is not None:
        people["parent"] = {"age": {2026: 40}}
        people["child"] = {"age": {2026: 10}, **child}
        units["illinois"] = {"members": ["parent", "child"]}
        homes["illinois"] = {"members": ["parent", "child"], "state_code": {2026: "IL"}}
        if not child:
            homes["illinois"]["state_code"][2024] = "IL"
    sim = Simulation(
        tax_benefit_system=SYSTEM,
        situation={"people": people, "tax_units": units, "households": homes},
    )
    n = len(wages)
    return np.column_stack(
        [
            sim.calculate("medicare_irmaa_magi_two_years_prior", 2026)[:n],
            sim.calculate("gross_medicare_part_b_premium", 2026)[:n],
            part_d_irmaa(sim, 2026)[:n],
        ]
    )


def test_earlier_non_income_entries_preserve_solo_estimates():
    # CBO per-capita AGI ratio, 2024 to 2026. CMS monthly base $202.90,
    # B adjustments $81.20 and $446.30, D adjustments $14.50 and $83.30.
    factor = (16_685_900 / 346_588) / (18_810_400 / 352_304)
    wages = [(2026, 130_000), (2026, 250_000)]
    solo = np.vstack([worker_returns([entry]) for entry in wages])
    np.testing.assert_allclose(
        solo,
        [[130_000 * factor, 3_409.20, 174], [250_000 * factor, 7_790.40, 999.60]],
        rtol=0,
        atol=0.02,
    )
    for child in (
        {"il_bap_support_share": {2025: "MORE_THAN_HALF"}},
        {"is_il_bap_qualified_additional_resident": {2024: True}},
        {"age": {2024: 8, 2026: 10}},
        {},  # Earlier Illinois state alone.
        {
            "il_bap_support_share": {2025: "NOT_STATED"},
            "is_il_bap_qualified_additional_resident": {2024: False},
        },
    ):
        np.testing.assert_array_equal(worker_returns(wages, child), solo)
    # The first worker's own 2024 age makes 2024 count. With no wages
    # that year, only the base premium applies: 12 x $202.90 = $2,434.80.
    expected = solo.copy()
    expected[0] = [0, 2_434.80, 0]
    np.testing.assert_allclose(
        worker_returns(wages, earlier_age=True), expected, rtol=0, atol=0.005
    )


def test_each_return_uses_its_own_income_year_in_either_order():
    wages = [(2026, 130_000), (2024, 120_000), (2025, 130_000)]
    # For the last worker use (16,685,900 / 346,588) / (17,837,900 / 349,806).
    expected = [[magi, 3_409.20, 174] for magi in (117_219.27, 120_000, 122_733.47)]
    for order in (1, -1):
        np.testing.assert_allclose(
            worker_returns(wages[::order]), expected[::order], rtol=0, atol=0.02
        )


@pytest.mark.parametrize(
    "name", ["adjusted_gross_income", "medicare_irmaa_tax_year_magi"]
)
def test_zero_return_belongs_only_to_the_worker_who_supplied_it(name):
    # Zero MAGI leaves 12 x $202.90, without either adjustment.
    np.testing.assert_allclose(
        worker_returns([(2026, 130_000)] * 2, zero=(name, 2024)),
        [[0, 2_434.80, 0], [117_219.27, 3_409.20, 174]],
        rtol=0,
        atol=0.02,
    )


def test_direct_zero_lookback_overrides_estimated_income():
    np.testing.assert_allclose(
        worker_returns(
            [(2026, 130_000)], zero=("medicare_irmaa_magi_two_years_prior", 2026)
        ),
        [[0, 2_434.80, 0]],
        rtol=0,
        atol=0.01,
    )


HISTORIES = {
    "zero": {"employment_income": {2024: 0, 2026: 610_000}},
    "age": {"age": {2024: 68, 2026: 70}, "employment_income": {2026: 130_000}},
    "future": {"employment_income": {2027: 610_000}},
    "interest": {"taxable_interest_income": {2025: 650_000, 2026: 0}},
    "parent": {"employment_income": {2026: 185_000}},
    "high": {"employment_income": {2026: 610_000}},
}


def history_simulation(names, histories=HISTORIES, unlisted=(), axes=None):
    people, units, homes = {}, {}, {}
    for name in names:
        if name == "illinois":
            people[name] = {
                "age": {2026: 10},
                "is_il_bap_qualified_additional_resident": {2024: True},
            }
            people["adult"] = {"age": {2026: 40}}
            units[name] = {"members": ["adult", name]}
            homes[name] = {"members": ["adult", name], "state_code": {2026: "IL"}}
            continue
        people[name] = {
            "age": {2026: 70},
            "is_medicare_eligible": {2026: True},
            "medicare_part_d_enrolled": {2026: True},
            **histories[name],
        }
        units[name] = {"members": [name], "filing_status": {2026: "SINGLE"}}
        if name not in unlisted:
            homes[name] = {"members": [name]}
        if name == "parent":
            people["child"] = {"age": {2026: 20}, "employment_income": {2026: 28_000}}
            units["child"] = {"members": ["child"]}
            homes[name]["members"].append("child")
    situation = {"people": people, "tax_units": units, "households": homes}
    if axes:
        situation["axes"] = axes
    return Simulation(
        tax_benefit_system=SYSTEM, situation=situation, default_input_period=2026
    )


def history_results(sim):
    units = sim.populations["tax_unit"]
    return np.column_stack(
        [
            sim.calculate("medicare_irmaa_magi_two_years_prior", 2026),
            units.sum(sim.calculate("gross_medicare_part_b_premium", 2026)),
            units.sum(part_d_irmaa(sim, 2026)),
        ]
    ).astype(np.float64)


def test_household_history_matches_solo_in_both_orders_and_branches():
    solo = np.vstack(
        [history_results(history_simulation([name]))[0] for name in HISTORIES]
    )
    # Base only, or 12 x ($202.90 + $487 + $91) at the top and
    # 12 x ($202.90 + $202.90 + $37.50) for the parent's return.
    np.testing.assert_array_equal(
        solo[:, 1:].sum(axis=1).round(2),
        [2_434.80, 2_434.80, 2_434.80, 9_370.80, 5_319.60, 9_370.80],
    )
    # $650,000 x (16,685,900 / 346,588) / (17,837,900 / 349,806).
    assert solo[3, 0] == pytest.approx(613_667.33, abs=0.05)
    names = [*HISTORIES, "illinois"]
    for order in (names, names[::-1]):
        sim = history_simulation(order)
        rows = [list(sim.populations["tax_unit"].ids).index(name) for name in HISTORIES]
        for calculation in (sim.get_branch("comparison"), sim):
            np.testing.assert_array_equal(history_results(calculation)[rows], solo)


@pytest.mark.parametrize(
    "variable, amounts",
    [
        ("medicare_irmaa_tax_year_magi", [0, 150_000]),
        ("adjusted_gross_income", [0, 0]),
        ("medicare_irmaa_tax_year_magi", [0, 0]),
        ("employment_income", [0, 0]),
    ],
)
def test_later_array_includes_zero_for_every_worker(variable, amounts):
    workers = {
        "first": HISTORIES["high"],
        "second": {"employment_income": {2026: 610_000 if amounts[1] else 130_000}},
    }
    sim = history_simulation(workers, workers)
    sim.set_input(variable, 2024, np.array(amounts))
    result = history_results(sim)
    np.testing.assert_array_equal(result[:, 0], amounts)
    np.testing.assert_array_equal(
        result[:, 1:].sum(axis=1).round(2),
        [2_434.80, 5_319.60 if amounts[1] else 2_434.80],
    )


@pytest.mark.parametrize("amount, charges", [(120_000, 3_583.20), (0, 2_434.80)])
def test_later_array_counts_beside_an_entry_stored_under_its_name(amount, charges):
    # The model stores entered wages under the name that the array uses, so the
    # first worker's entry for 2024 and the array share their name and year.
    workers = {
        "entered": {"employment_income": {2024: 50_000}},
        "neighbor": {"employment_income": {2026: 610_000}},
    }
    wages = {"entered": 50_000, "neighbor": amount}
    for order in (list(workers), list(workers)[::-1]):
        sim = history_simulation(order, workers)
        sim.set_input(
            "employment_income_before_lsr",
            2024,
            np.array([wages[name] for name in order]),
        )
        result = history_results(sim)
        np.testing.assert_array_equal(result[:, 0], [wages[name] for name in order])
        np.testing.assert_array_equal(
            result[[order.index(name) for name in workers], 1:].sum(axis=1).round(2),
            [2_434.80, charges],
        )


def both_orders(histories, **kwargs):
    """Each return's MAGI and 2026 charges, in both orders of the homes."""
    for order in (list(histories), list(histories)[::-1]):
        sim = history_simulation(order, histories, **kwargs)
        units = list(sim.populations["tax_unit"].ids)
        results = history_results(sim)[[units.index(name) for name in histories]]
        yield results[:, 0], results[:, 1:].sum(axis=1).round(2)


def test_person_whom_no_household_lists_keeps_the_solo_charges():
    # Core gives the guest a home of their own after the two that are listed.
    histories = {
        "listed": {"employment_income": {2026: 130_000}},
        "guest": {"employment_income": {2026: 250_000}},
        "earlier": {"employment_income": {2024: 120_000}},
    }
    for _, charges in both_orders(histories, unlisted=["guest"]):
        np.testing.assert_array_equal(charges, [3_583.20, 8_790, 3_583.20])


def test_chart_of_2024_wages_is_an_entry_of_the_worker_it_varies():
    # $0, $125,000 and $250,000 of wages in 2024 for one worker. The other
    # worker has no entry for that year and keeps the estimate.
    histories = {
        "varied": {"employment_income": {2026: 610_000}},
        "neighbor": {"employment_income": {2026: 130_000}},
    }
    for order in (list(histories), list(histories)[::-1]):
        row = order.index("varied")
        sim = history_simulation(
            order,
            histories,
            axes=[
                [
                    {
                        "name": "employment_income",
                        "index": row,
                        "period": "2024",
                        "min": 0,
                        "max": 250_000,
                        "count": 3,
                    }
                ]
            ],
        )
        charges = history_results(sim)[:, 1:].sum(axis=1).round(2).reshape(3, 2)
        np.testing.assert_array_equal(charges[:, row], [2_434.80, 3_583.20, 8_790])
        np.testing.assert_array_equal(charges[:, 1 - row], [3_583.20] * 3)


def test_renamed_undated_and_default_entries_count_as_when_alone():
    histories = {
        # The model stores this entry under another name. It is for 2024, so
        # that year's other income is taken as given: none.
        "renamed": {
            "or_statewide_transit_taxable_wages": {2024: 50_000},
            "employment_income": {2026: 130_000},
        },
        "undated": {"employment_income": 250_000},
        # A website may enter every default for the benefit year.
        "defaults": {
            "employment_income": {2026: 130_000},
            "taxable_interest_income": {2026: 0},
            "is_blind": {2026: False},
        },
    }
    solo = np.vstack(
        [
            history_results(history_simulation([name], histories))[0]
            for name in histories
        ]
    )
    expected = [2_434.80, 8_790, 3_583.20]
    np.testing.assert_array_equal(solo[:, 1:].sum(axis=1).round(2), expected)
    for magi, charges in both_orders(histories):
        np.testing.assert_array_equal(magi, solo[:, 0])
        np.testing.assert_array_equal(charges, expected)


@pytest.mark.parametrize("reverse", [False, True])
def test_income_before_the_model_starts_belongs_to_its_own_household(reverse):
    # The charges for 2015 follow the income of 2013, before the first modeled
    # year. One worker enters it. For the other, the income of 2015 stands in,
    # unchanged, because the index is held at its 2015 value before then.
    people = {
        "entered": {"age": {2015: 70}},
        "estimated": {"age": {2015: 70}, "employment_income": {2015: 130_000}},
    }
    expected = {"entered": 200_000, "estimated": 130_000}
    names = list(people)[::-1] if reverse else list(people)
    units = {name: {"members": [name]} for name in names}
    units["entered"]["adjusted_gross_income"] = {2013: 200_000}
    sim = Simulation(
        tax_benefit_system=SYSTEM,
        situation={
            "people": {name: people[name] for name in names},
            "tax_units": units,
            "households": {name: {"members": [name]} for name in names},
        },
    )
    np.testing.assert_allclose(
        sim.calculate("medicare_irmaa_magi_two_years_prior", 2015),
        [expected[name] for name in names],
        rtol=0,
        atol=0.02,
    )


@pytest.mark.parametrize(
    "first",
    [{"employment_income": 130_000}, {"taxable_interest_income": {2024: 125_000}}],
    ids=["both-undated", "one-dated"],
)
def test_income_without_default_period_matches_solo(first):
    people = {"first": first, "second": {"employment_income": 250_000}}

    def results(names):
        sim = Simulation(
            tax_benefit_system=SYSTEM,
            situation={
                "people": {name: {"age": {2026: 70}, **people[name]} for name in names},
                "tax_units": {name: {"members": [name]} for name in names},
                "households": {name: {"members": [name]} for name in names},
            },
        )
        # US supplies 2026 during construction. Exercise the stored records
        # without either default available to the lookback calculation.
        sim.default_input_period = None
        sim._ltss_builder_default_period = None
        return history_results(sim)

    solo = np.vstack([results([name]) for name in people])
    together = results(people)
    np.testing.assert_array_equal(together, solo)
    # CMS 2026 single schedule. $130,000 and $250,000 deflated to 2024
    # fall in tiers one and four. $125,000 entered for 2024 is tier one.
    # 12 * (202.90 + 81.20 + 14.50) and 12 * (202.90 + 446.30 + 83.30).
    np.testing.assert_array_equal(
        together[:, 1:].sum(axis=1).round(2), [3_583.2000, 8_790.0000]
    )


def test_all_time_entry_does_not_start_income_history():
    sim = senior(
        {
            "is_household_head": True,
            "age": {2026: 70},
            "employment_income": {2024: 125_000},
        }
    )
    assert earliest_input_year(sim) == 2024
    # CMS 2026 single tier one. 12 * (202.90 + 81.20 + 14.50).
    assert history_results(sim)[0, 1:].sum().round(2) == 3_583.2000


def test_undated_wages_beside_another_workers_2024_wages_without_defaults():
    workers = {
        "dated": {"employment_income": {2024: 125_000}},
        "undated": {"employment_income": 250_000},
    }

    def charges(order):
        sim = history_simulation(order, workers)
        sim.default_input_period = sim._ltss_builder_default_period = None
        return history_results(sim)[:, 1:].sum(axis=1)

    # CMS 2026 single. $125,000 is tier one. $250,000 times
    # (16,685,900 / 346,588) / (18,810,400 / 352,304) is tier four.
    # 12 * (202.90 + 81.20 + 14.50) and 12 * (202.90 + 446.30 + 83.30).
    solo = np.array([charges([name])[0] for name in workers])
    np.testing.assert_allclose(solo, [3_583.2000, 8_790.0000], rtol=0, atol=0.001)
    for step in (1, -1):
        np.testing.assert_array_equal(charges(list(workers)[::step]), solo[::step])


def test_household_head_with_undated_wage_axis_beside_dated_worker():
    workers = {
        "dated": {"employment_income": {2024: 125_000}},
        "varied": {"is_household_head": True},
    }

    def charges(order):
        axis = {
            "name": "employment_income",
            "index": order.index("varied"),
            "min": 0,
            "max": 250_000,
            "count": 2,
        }
        sim = history_simulation(order, workers, axes=[[axis]])
        sim.default_input_period = sim._ltss_builder_default_period = None
        return history_results(sim)[:, 1:].sum(axis=1).reshape(2, len(order))

    # The all-time head flag supplies no year. CMS 2026 single, zero wages
    # give 12 * 202.90, and $250,000 deflated to tier four gives
    # 12 * (202.90 + 446.30 + 83.30). The neighbor stays in tier one,
    # 12 * (202.90 + 81.20 + 14.50), at both chart points.
    solo = charges(["varied"])[:, 0]
    np.testing.assert_allclose(solo, [2_434.8000, 8_790.0000], rtol=0, atol=0.001)
    for order in (list(workers), list(workers)[::-1]):
        together = charges(order)
        np.testing.assert_array_equal(together[:, order.index("varied")], solo)
        np.testing.assert_allclose(
            together[:, order.index("dated")], 3_583.2000, rtol=0, atol=0.001
        )


def test_parent_sharing_home_with_adult_child_on_separate_return():
    def parent_charges(order, shared_return=False):
        people = {
            "parent": {"age": {2026: 70}, "employment_income": {2026: 920_000}},
            "child": {"age": {2024: 18, 2026: 20}},
        }
        units = {name: {"members": [name]} for name in order}
        if shared_return:
            units = {"parent": {"members": order}}
        sim = Simulation(
            tax_benefit_system=SYSTEM,
            situation={
                "people": {name: people[name] for name in order},
                "tax_units": units,
                "households": {"home": {"members": order}},
            },
        )
        return history_results(sim)[list(units).index("parent"), 1:].sum()

    # CMS 2026 single. Both the actual $920,000 and the estimate
    # $920,000 * (16,685,900 / 346,588) / (18,810,400 / 352,304)
    # exceed $500,000: 12 * (202.90 + 487 + 91). On one return the
    # child's 2024 age counts, leaving zero entered wages: 12 * 202.90.
    solo = parent_charges(["parent"])
    assert solo == pytest.approx(9_370.8000, abs=0.001)
    for order in (["parent", "child"], ["child", "parent"]):
        assert parent_charges(order) == solo
    assert parent_charges(["parent", "child"], shared_return=True) == pytest.approx(
        2_434.8000, abs=0.001
    )
