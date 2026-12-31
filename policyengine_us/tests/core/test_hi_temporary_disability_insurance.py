"""Invariants for Hawaii's employee temporary disability insurance contribution.

YAML covers the policy examples. This module covers what one YAML case cannot
state:

1. Code against published figures. The wage base parameter follows HRS
   392-43(b)(2) from each DLIR notice's average annual wage, rounded to $100 as
   HRS 383-61(b) computes it, and for 2000-2002, when no notice was found, from
   the unemployment insurance taxable wage base, which 383-61(b) sets at that
   rounded average. Each notice's own base follows from the same average
   before rounding; each notice's maximum weekly deduction is 0.5% of its base;
   the two bases stay within the gap that rounding can open; and in each year
   with both figures, the unemployment insurance base equals the notice's
   average rounded to $100.
2. The annual formula against the weekly statute. The law caps wages week by
   week. For any wages spread over a worker's weeks, the annual amount is at
   least the weekly sum, and the two match when wages are even.
3. Properties across drawn batches of workers: bounds, monotonicity in wages,
   state masking, and aggregation to the tax unit.
4. Qualification. Previous-year history can only add workers, and exactly the
   workers whose history clears the wages, weeks and hours minimums, when the
   simulation year's pay, excluded payments, weeks and hours are on file.
   Before 2015 the history uses supplied values and calculates deferrals from
   supplied requests. Calculation order leaves qualification unchanged.
5. Net income. Removing the contribution raises household net income by exactly
   the contribution.

Intended differences from the published figures:

- HRS 392-43(b)(2) takes the average annual wage as HRS 383-61(b) determines
  it, and 383-61(b) computes that average rounded to the nearest hundred
  dollars. DLIR's notices use the average before rounding, so the parameter
  runs from 0.84 below to 1.15 above the published base
  (us-hi:tdi-wage-base-rounded-average in source_conflicts/candidates.yaml).
- The parameter rounds the base once, to the cent. The 2010 notice does the
  same; every other notice rounds the weekly wage to the cent first, which
  would move 16 of the 27 parameter values for 2000-2026 by a cent.
- A full-year worker over the cap pays 52 * 0.5% * base here. DLIR rounds each
  week's maximum deduction to the cent, so 52 weeks of it differ by at most 26
  cents.
"""

from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system as SYSTEM
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR

CONTRIBUTION = "hi_employee_temporary_disability_insurance_contribution"
QUALIFIED = "hi_temporary_disability_insurance_qualified"
TOLERANCE = 0.01  # dollars
RATE = Decimal("0.005")  # HRS 392-43(a)
FACTOR = Decimal("1.21")  # HRS 392-43(b)(2)

# Transcribed from each year's DLIR notice, independent of the parameter file:
# state average annual wage, maximum weekly wage base, maximum weekly deduction.
# The 2003 notice survives only as a scan, so its figures come from the image.
NOTICES = {
    2003: ("30184.73", "702.38", "3.51"),  # Reported transcription.
    2004: ("30972.13", "720.70", "3.60"),
    2005: ("32336.24", "752.44", "3.76"),
    2006: ("34023.65", "791.70", "3.96"),
    2007: ("35250.68", "820.26", "4.10"),
    2008: ("36209.17", "842.56", "4.21"),
    2009: ("37718.93", "877.69", "4.39"),
    2010: ("38750.59", "901.70", "4.51"),
    2011: ("38002.62", "884.29", "4.42"),
    2012: ("38818.32", "903.28", "4.52"),
    2013: ("39613.57", "921.78", "4.61"),
    2014: ("40398.56", "940.05", "4.70"),
    2015: ("40879.44", "951.23", "4.76"),
    2016: ("42217.41", "982.36", "4.91"),
    2017: ("43976.82", "1023.31", "5.12"),
    2018: ("45924.45", "1068.62", "5.34"),
    2019: ("46760.69", "1088.08", "5.44"),
    2020: ("48108.20", "1119.44", "5.60"),
    2021: ("47397.51", "1102.90", "5.51"),
    2022: ("51582.77", "1200.30", "6.00"),
    2023: ("56662.05", "1318.48", "6.59"),
    2024: ("59081.47", "1374.78", "6.87"),
    2025: ("61958.21", "1441.72", "7.21"),
    2026: ("64471.82", "1500.21", "7.50"),
}
# DLIR's unemployment insurance taxable wage base, from its December 2019 trust
# fund evaluation (Appendix B) for 2000-2020 and its tax rate schedule page for
# 2021-2026. HRS 383-61(b) sets that base at the rounded average annual wage.
# HRS 383-61(c) set it in 2008-2011, so those years stay out. No TDI notice was
# found for 2000-2002, so the parameter takes those years' averages from here.
UI_BASES = {
    2000: 27_500,
    2001: 28_400,
    2002: 29_300,
    2003: 30_200,
    2004: 31_000,
    2005: 32_300,
    2006: 34_000,
    2007: 35_300,
    2012: 38_800,
    2013: 39_600,
    2014: 40_400,
    2015: 40_900,
    2016: 42_200,
    2017: 44_000,
    2018: 45_900,
    2019: 46_800,
    2020: 48_100,
    2021: 47_400,
    2022: 51_600,
    2023: 56_700,
    2024: 59_100,
    2025: 62_000,
    2026: 64_500,
}
YEARS = sorted(set(NOTICES) | set(UI_BASES))
# HRS 383-11(1)(A) and (4)(A).
DEFERRALS = (
    "traditional_401k_contributions",
    "roth_401k_contributions",
    "traditional_403b_contributions",
    "roth_403b_contributions",
)
GROUP_ENTITIES = (
    "tax_units",
    "spm_units",
    "families",
    "marital_units",
    "households",
)
TDI = SYSTEM.parameters.gov.states.hi.tax.payroll.temporary_disability_insurance

# A batch's cost is mostly per-variable overhead, so each example is a batch of
# workers and there are few examples.
SETTINGS = dict(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


def cents(amount):
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def to_hundreds(amount):
    return (amount / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 100


def statutory_base(year):
    # HRS 383-61(b) rounds the average to the nearest hundred dollars, and HRS
    # 392-43(b)(2) takes one fifty-second of it times 1.21.
    if year in NOTICES:
        average = Decimal(NOTICES[year][0])
    else:
        average = Decimal(UI_BASES[year])
    return cents(to_hundreds(average) * FACTOR / 52)


def base_for(year):
    return float(statutory_base(year))


def simulate(year, workers, **overrides):
    period = str(year)
    previous = str(year - 1)
    situation = {"people": {}, **{entity: {} for entity in GROUP_ENTITIES}}
    for i, worker in enumerate(workers):
        person = f"person_{i}"
        situation["people"][person] = {
            "age": {period: 40},
            "employment_income": {
                previous: worker.get("previous_wages", 0),
                period: worker["wages"],
            },
            "pre_tax_health_insurance_premiums": {period: worker.get("premiums", 0)},
            "military_basic_pay": {period: worker.get("military", 0)},
            "dependent_care_employer_benefits": {
                period: worker.get("dependent_care", 0)
            },
            **{
                kind: {
                    period: worker.get("deferral", 0)
                    if kind == worker.get("deferral_kind")
                    else 0
                }
                for kind in DEFERRALS
            },
            "weeks_worked": {
                previous: worker.get("previous_weeks", 0),
                period: worker.get("weeks", 0),
            },
            "weekly_hours_worked_before_lsr": {
                previous: worker.get("previous_hours", 0),
                period: worker.get("hours", 0),
            },
            **{name: {period: value} for name, value in overrides.items()},
        }
        for entity in GROUP_ENTITIES:
            situation[entity][f"{entity}_{i}"] = {"members": [person]}
        situation["households"][f"households_{i}"]["state_code"] = {
            period: worker.get("state", "HI")
        }
    return Simulation(tax_benefit_system=SYSTEM, situation=situation)


@pytest.mark.parametrize("year", YEARS)
def test_parameters_follow_the_statute_from_each_average(year):
    instant = f"{year}-01-01"
    assert TDI.maximum_weekly_wage_base(instant) == pytest.approx(
        base_for(year), abs=1e-9
    )
    assert TDI.employee_rate(instant) == float(RATE)


def test_2003_wage_base_references_the_ui_table_and_historical_notice():
    urls = {
        source["href"] for source in TDI.maximum_weekly_wage_base.metadata["reference"]
    }
    assert (
        "https://labor.hawaii.gov/wp-content/uploads/2020/01/UI-Fund-Evaluation-2020.pdf#page=29"
        in urls
    )
    assert "http://dlir.state.hi.us:80/dcd/WC%20weekly%20wage%20base.pdf#page=1" in urls


@pytest.mark.parametrize("year", sorted(set(NOTICES) & set(UI_BASES)))
def test_unemployment_base_is_the_notice_average_rounded(year):
    assert to_hundreds(Decimal(NOTICES[year][0])) == UI_BASES[year]


@pytest.mark.parametrize("year", sorted(NOTICES))
def test_notice_applies_the_formula_to_the_average_before_rounding(year):
    annual_wage, base, deduction = (Decimal(value) for value in NOTICES[year])
    rounded_once = cents(annual_wage / 52 * FACTOR)
    weekly_wage_rounded_first = cents(cents(annual_wage / 52) * FACTOR)
    assert base == (rounded_once if year == 2010 else weekly_wage_rounded_first)
    assert deduction == cents(base * RATE)
    assert abs(52 * base * RATE - 52 * deduction) <= Decimal("0.26")
    # Rounding moves the average by at most 50, so the bases differ by at most
    # 50 * 1.21 / 52 = 1.1635, plus up to 0.016 of rounding to cents.
    assert abs(statutory_base(year) - base) <= Decimal("1.18")


workers = st.fixed_dictionaries(
    {
        "state": st.sampled_from(["HI", "HI", "HI", "TX"]),
        "wages": st.one_of(
            st.sampled_from([0, 399, 400, 1_000_000]),
            st.integers(-5_000, 200_000),
        ),
        "premiums": st.one_of(st.just(0), st.integers(0, 10_000)),
        "military": st.one_of(st.just(0), st.integers(0, 10_000)),
        "deferral": st.one_of(st.just(0), st.integers(0, 10_000)),
        "deferral_kind": st.sampled_from(DEFERRALS),
        "dependent_care": st.one_of(st.just(0), st.integers(0, 5_000)),
        "weeks": st.one_of(st.sampled_from([0, 13, 14, 52]), st.integers(1, 52)),
        "hours": st.one_of(st.sampled_from([0, 19, 20, 40]), st.integers(1, 80)),
    }
)


def pinned_worker(wages, weeks=52, hours=40, state="HI", **amounts):
    return {
        "state": state,
        "wages": wages,
        "premiums": amounts.get("premiums", 0),
        "military": amounts.get("military", 0),
        "deferral": amounts.get("deferral", 0),
        "deferral_kind": amounts.get("deferral_kind", DEFERRALS[0]),
        "dependent_care": amounts.get("dependent_care", 0),
        "weeks": weeks,
        "hours": hours,
    }


@settings(**SETTINGS)
@given(
    year=st.sampled_from(YEARS),
    batch=st.lists(workers, min_size=5, max_size=30),
    bump=st.integers(1, 20_000),
)
# Pin batches that reach the cap in 2000, the first modeled year, and in 2003,
# the year of the oldest notice.
@example(
    year=2000,
    batch=[
        pinned_worker(1_000_000),
        pinned_worker(33_275),  # Just over 52 * 639.90 = 33,274.80.
        pinned_worker(200_000, weeks=14, hours=20, premiums=5_000, deferral=10_000),
        pinned_worker(399, weeks=13, hours=19),
        pinned_worker(1_000_000, state="TX"),
    ],
    bump=1,
)
@example(
    year=2003,
    batch=[
        pinned_worker(1_000_000),
        pinned_worker(36_542),  # Just over 52 * 702.73 = 36,541.96.
        pinned_worker(200_000, weeks=14, hours=20, premiums=5_000, deferral=10_000),
        pinned_worker(399, weeks=13, hours=19),
        pinned_worker(5_000, deferral=1_000, deferral_kind="roth_401k_contributions"),
        pinned_worker(5_000, deferral=1_000, deferral_kind="roth_403b_contributions"),
        pinned_worker(1_000_000, state="TX"),
    ],
    bump=1,
)
def test_contribution_properties(year, batch, bump):
    period = str(year)
    sim = simulate(year, batch)
    contribution = sim.calculate(CONTRIBUTION, period)
    raised = simulate(
        year, [{**worker, "wages": worker["wages"] + bump} for worker in batch]
    ).calculate(CONTRIBUTION, period)

    in_hawaii = np.array([worker["state"] == "HI" for worker in batch])
    wages = np.array(
        [
            max(
                0,
                worker["wages"]
                - worker["premiums"]
                - worker["military"]
                - (
                    worker["deferral"]
                    if year >= 2006
                    or worker["deferral_kind"].startswith("traditional_")
                    else 0
                ),
            )
            for worker in batch
        ],
        dtype=float,
    )
    weeks = np.array([worker["weeks"] or 52 for worker in batch], dtype=float)
    limit = float(RATE) * np.minimum(wages, base_for(year) * weeks)

    # Bounds, for every input.
    assert (contribution >= 0).all()
    assert (contribution <= limit + TOLERANCE).all()
    # State masking.
    assert (contribution[~in_hawaii] == 0).all()
    # More wages never lower the contribution.
    assert (raised >= contribution - TOLERANCE).all()
    # Each worker files alone, so the tax unit total is that worker's amount.
    assert sim.calculate("hi_employee_state_payroll_tax", period) == pytest.approx(
        contribution, abs=TOLERANCE
    )
    assert sim.calculate("employee_state_payroll_tax", period)[
        in_hawaii
    ] == pytest.approx(contribution[in_hawaii], abs=TOLERANCE)


@settings(**SETTINGS)
@given(
    year=st.sampled_from(YEARS),
    batch=st.lists(
        st.tuples(
            workers,
            st.sampled_from([0, 399, 400, 10_000]),
            st.sampled_from([0, 13, 14, 52]),
            st.sampled_from([0, 19, 20, 40]),
        ),
        min_size=5,
        max_size=30,
    ),
)
def test_previous_year_history_only_adds_workers_who_clear_it(year, batch):
    # simulate() enters the simulation year's weeks and hours, zero included,
    # so no history carries into that year.
    period = str(year)
    alone = simulate(year, [worker for worker, _, _, _ in batch]).calculate(
        QUALIFIED, period
    )
    with_history = simulate(
        year,
        [
            {
                **worker,
                "previous_wages": wages,
                "previous_weeks": weeks,
                "previous_hours": hours,
            }
            for worker, wages, weeks, hours in batch
        ],
    ).calculate(QUALIFIED, period)

    in_hawaii = np.array([worker["state"] == "HI" for worker, _, _, _ in batch])

    clears = np.array(
        [
            wages >= 400 and weeks >= 14 and hours >= 20
            for _, wages, weeks, hours in batch
        ]
    )
    assert (with_history[in_hawaii] == (alone | clears)[in_hawaii]).all()
    assert not with_history[~in_hawaii].any()


def test_history_before_the_first_modeled_year_is_read_not_calculated():
    # A short 2015 passes on 2014 history provided as inputs, and 2014 keeps
    # only those inputs: the model calculates and caches nothing before 2015.
    year = FIRST_MODELED_YEAR
    sim = simulate(
        year,
        [
            {
                "wages": 900,
                "weeks": 1,
                "hours": 40,
                "previous_wages": 52_000,
                "previous_weeks": 52,
                "previous_hours": 40,
                "state": "HI",
            }
        ],
    )
    assert sim.calculate(QUALIFIED, str(year)).tolist() == [True]
    early = {
        name
        for population in sim.populations.values()
        for name, holder in population._holders.items()
        for known in holder.get_known_periods()
        if known.unit != "eternity" and known.start.year < FIRST_MODELED_YEAR
    }
    assert early == {
        "employment_income_before_lsr",
        "weeks_worked",
        "weekly_hours_worked_before_lsr",
    }


def test_historical_deferral_reduces_prior_wages_in_either_calculation_order():
    # The 2014 request generates the same deferral before or during qualification.
    year = FIRST_MODELED_YEAR
    previous = str(year - 1)
    worker = {
        "wages": 900,
        "weeks": 1,
        "hours": 40,
        "previous_wages": 10_000,
        "previous_weeks": 52,
        "previous_hours": 40,
        "state": "HI",
    }
    results = []
    for calculate_deferral_first in (False, True):
        sim = simulate(year, [worker])
        sim.set_input(
            "traditional_401k_contributions_desired", previous, np.array([9_700.0])
        )
        if calculate_deferral_first:
            deferral = sim.calculate("traditional_401k_contributions", previous)
            assert deferral.tolist() == pytest.approx([9_700])
        results.append(
            (
                sim.calculate(QUALIFIED, str(year)).tolist(),
                sim.calculate(CONTRIBUTION, str(year)).tolist(),
            )
        )
    # 10,000 - 9,700 = 300 in 2014, below 400. One week in 2015 is below 14.
    for qualified, contribution in results:
        assert qualified == [False]
        assert contribution == [0]


# At least 14 weeks of at least 30 dollars clears the $400 and 14-week test.
weekly_wages = st.lists(st.integers(30, 4_000), min_size=14, max_size=52)


@settings(**SETTINGS)
@given(
    year=st.sampled_from(YEARS),
    batch=st.lists(weekly_wages, min_size=3, max_size=15),
)
def test_annual_amount_is_the_limit_of_the_weekly_statute(year, batch):
    base = base_for(year)
    annual = simulate(
        year,
        [{"wages": sum(series), "weeks": len(series), "hours": 40} for series in batch],
    ).calculate(CONTRIBUTION, str(year))

    statute = np.array(
        [sum(float(RATE) * min(wage, base) for wage in series) for series in batch]
    )
    assert (annual >= statute - TOLERANCE).all()

    even = np.array(
        [
            len(series) * float(RATE) * min(sum(series) / len(series), base)
            for series in batch
        ]
    )
    assert annual == pytest.approx(even, abs=TOLERANCE)


def test_contribution_lowers_household_net_income_dollar_for_dollar():
    period = "2026"
    batch = [{"wages": wages} for wages in (30_000, 60_000, 100_000)]
    baseline = simulate(2026, batch)
    without = simulate(2026, batch, **{CONTRIBUTION: 0})

    contribution = baseline.calculate(CONTRIBUTION, period)
    # 0.5% of 30,000 and 60,000, then 0.5% * 52 * 1,500.87.
    assert contribution == pytest.approx([150, 300, 390.2262], abs=TOLERANCE)

    for variable in (
        "employee_state_payroll_tax",
        "employee_payroll_tax",
        "household_tax_before_refundable_credits",
    ):
        added = baseline.calculate(variable, period) - without.calculate(
            variable, period
        )
        assert added == pytest.approx(contribution, abs=TOLERANCE), variable

    lost = without.calculate("household_net_income", period) - baseline.calculate(
        "household_net_income", period
    )
    assert lost == pytest.approx(contribution, abs=TOLERANCE)


# How each entry names the state, and what the worker owes: $600 * 0.5% = $3 if
# last year's work counts as Hawaii work, and $0 if it doesn't.
STATE_ENTRIES = {
    "state_name": {"HI": "HI", "CA": "CA", "TX": "TX"},
    "state_code": {"HI": "HI", "CA": "CA", "TX": "TX"},
    "state_code_str": {"HI": "HI", "CA": "CA", "TX": "TX"},
    "state_fips": {"HI": 15, "CA": 6, "TX": 48},
}
OWED_BY_LAST_STATE = {None: 3, "HI": 3, "CA": 0, "TX": 0}


@pytest.mark.parametrize("year", [2004, 2026])
@pytest.mark.parametrize("entry", list(STATE_ENTRIES))
def test_only_the_own_households_last_state_decides(entry, year):
    # Each worker earned $39,000 over 52 weeks of 40 hours last year and $600 in
    # one week this year. None entered no state for last year.
    names = STATE_ENTRIES[entry]
    period, previous = str(year), str(year - 1)

    def owed(last_states, **stored):
        situation = {"people": {}, "households": {}}
        for i, last_state in enumerate(last_states):
            situation["people"][f"worker_{i}"] = {
                "age": {period: 40},
                "employment_income": {previous: 39_000, period: 600},
                "weeks_worked": {previous: 52, period: 1},
                "weekly_hours_worked_before_lsr": {previous: 40, period: 40},
            }
            state = {period: names["HI"]}
            if last_state is not None:
                state[previous] = names[last_state]
            situation["households"][f"home_{i}"] = {
                "members": [f"worker_{i}"],
                entry: state,
                **stored,
            }
        sim = Simulation(tax_benefit_system=SYSTEM, situation=situation)
        return sim.calculate(CONTRIBUTION, period).tolist()

    homes = list(OWED_BY_LAST_STATE)
    alone = [[home] for home in homes]
    for batch in (*alone, [None, "HI"], ["HI", None], homes, homes[::-1]):
        assert owed(batch) == pytest.approx(
            [OWED_BY_LAST_STATE[home] for home in batch], abs=TOLERANCE
        ), batch
    # A caller that stores every blank entry's default for this year stores true
    # for the record of who entered a state. Last year's record still holds.
    stored = {"state_was_entered": {period: True}}
    assert owed([None, "HI", "CA"], **stored) == pytest.approx([3, 3, 0], abs=TOLERANCE)


@pytest.mark.parametrize("year", [2004, 2026])
@pytest.mark.parametrize("entry", ["state_code", "state_name"])
@pytest.mark.parametrize("reverse", [False, True])
def test_household_state_with_year_and_january_inputs(year, entry, reverse):
    current, prior = str(year), str(year - 1)
    a = {current: "HI"}
    b = {prior: "HI", current: "HI"}
    c = {prior + "-01": "HI", current: "HI"}
    california = {prior + "-01": "CA", current: "HI"}

    def check(states, expected, stored=False):
        people, homes = {}, {}
        for i, state in enumerate(states):
            worker = f"worker_{i}"
            people[worker] = {
                "age": {current: 40},
                "employment_income": {prior: 39_000, current: 600},
                "weeks_worked": {prior: 52, current: 1},
                "weekly_hours_worked_before_lsr": {prior: 40, current: 40},
            }
            if state is not None:
                home = {"members": [worker], entry: state.copy()}
                if stored:
                    home["state_was_entered"] = {current: True}
                homes[f"home_{i}"] = home
        if reverse:
            homes = dict(reversed(homes.items()))
        sim = Simulation(
            tax_benefit_system=SYSTEM, situation={"people": people, "households": homes}
        )
        assert sim.calculate(CONTRIBUTION, current).tolist() == expected, states

    # A qualifying Hawaii history gives $600 * 0.5% = $3. An explicit
    # California history or no Hawaii home this year gives $0.
    check([a, b, c], [3, 3, 3])
    check([a, {prior: "HI", current + "-01": "HI"}], [3, 3])
    check([a, b, c, california], [3, 3, 3, 0])
    check([a, b, c, None], [3, 3, 3, 0])
    check([b, b, c], [3, 3, 3])
    check([a, b, c], [3, 3, 3], stored=True)
    if entry == "state_name":
        check([a, c, None], [3, 3, 0])


def test_mixed_state_dates_record_each_year_and_the_swept_home():
    from policyengine_us.system import _normalize_household_states

    homes = {
        "a": {"state_code": {"year:2024:2": "HI"}},
        "b": {"state_code": {"2024-01": "CA"}},
        "c": {"state_was_entered": {"2024": True}},
    }
    axes = [[{"name": "state_code", "index": 2, "period": "2025"}]]
    result = _normalize_household_states({}, homes, None, axes)
    assert result == {
        "a": {**homes["a"], "state_was_entered": {"2024": True, "2025": True}},
        "b": {**homes["b"], "state_was_entered": {"2024": True, "2025": False}},
        "c": {"state_was_entered": {"2024": False, "2025": True}},
    }
    assert homes["c"] == {"state_was_entered": {"2024": True}}
    homes["c"]["state_code"] = {"invalid": "HI"}
    assert _normalize_household_states({}, homes, None, axes) is None


COVERAGE = "hi_temporary_disability_insurance_covered_employment"
TAXABLE = "hi_temporary_disability_insurance_taxable_wages"


def test_current_coverage_by_worker_and_year():
    # Both routes pass before the coverage exclusion. A prior exclusion
    # alone cannot disqualify a worker who clears the current test.
    worker = dict(
        wages=50_000,
        weeks=52,
        hours=40,
        previous_wages=39_000,
        previous_weeks=52,
        previous_hours=40,
    )
    sim = simulate(2003, [worker] * 3, state_payroll_premium_deduction_share=1)
    sim.set_input(COVERAGE, "2002", np.array(["COVERED", "UNKNOWN", "NOT_COVERED"]))
    sim.set_input(COVERAGE, "2003", np.array(["NOT_COVERED", "UNKNOWN", "UNKNOWN"]))
    assert sim.calculate(QUALIFIED, "2003").tolist() == [False, True, True]
    # 52 * $702.73 = $36,541.96. The last worker waits 14 weeks.
    assert sim.calculate(TAXABLE, "2003") == pytest.approx([0, 36541.96, 38 * 702.73])
    assert sim.calculate(CONTRIBUTION, "2003") == pytest.approx(
        [0, 182.7098, 38 * 702.73 * 0.005]
    )


def test_prior_coverage_overrides_state_and_limits_payrolls():
    worker = dict(
        wages=16_000,
        weeks=20,
        hours=40,
        previous_wages=39_000,
        previous_weeks=52,
        previous_hours=40,
    )
    batch = [worker] * 4 + [dict(worker, wages=n * 100, weeks=n) for n in (13, 14, 15)]
    sim = simulate(2003, batch, state_payroll_premium_deduction_share=1)
    sim.set_input("state_code", "2002", np.array(["TX", "TX"] + ["HI"] * 5))
    sim.set_input(
        COVERAGE,
        "2002",
        np.array(
            ["UNKNOWN", "COVERED", "NOT_COVERED", "UNKNOWN"] + ["NOT_COVERED"] * 3
        ),
    )
    # $800 exceeds the $702.73 cap. Six payrolls count after 14 weeks,
    # all twenty with covered history. At $100 only week 15 counts.
    assert sim.calculate(TAXABLE, "2003") == pytest.approx(
        [4216.38, 14054.60, 4216.38, 14054.60, 0, 0, 100]
    )
    assert sim.calculate(CONTRIBUTION, "2003") == pytest.approx(
        [21.0819, 70.273, 21.0819, 70.273, 0, 0, 0.50]
    )


def test_prior_exclusion_without_state_waits_for_wages():
    # $20 per week reaches $400 after 20 weeks. Unreported weeks
    # retain the annual cap. No current coverage answer is supplied.
    sim = simulate(
        2003,
        [pinned_worker(420, 21), pinned_worker(420, 0), pinned_worker(16000, 20)],
        state_payroll_premium_deduction_share=1,
    )
    sim.set_input(COVERAGE, "2002", np.array(["NOT_COVERED"] * 3))
    assert sim.calculate(CONTRIBUTION, "2003") == pytest.approx([0.10, 2.10, 21.0819])


@pytest.mark.parametrize(
    "prior_pay, hours, owed",
    [(300, 16, 0), (399.99, 16, 0), (400, 16, 104), (300, 20, 104)],
)
def test_low_covered_pay_beside_self_employment(prior_pay, hours, owed):
    # Last year's 52 weeks of 40 hours were a sole proprietor's, plus one short
    # shift for prior_pay. HRS 392-43(b)(1) needs 14 weeks of 20 paid hours in
    # covered work, so nothing is due at 16 hours a week now. From $400 the
    # annual test takes the weeks entered as covered. At 20 hours this year
    # passes alone: $20,800 * .005 = $104.
    worker = dict(
        wages=20_800,
        weeks=52,
        hours=hours,
        previous_wages=prior_pay,
        previous_weeks=52,
        previous_hours=40,
    )
    sim = simulate(2026, [worker], state_payroll_premium_deduction_share=1)
    assert sim.calculate(CONTRIBUTION, "2026") == pytest.approx([owed])


@pytest.mark.parametrize("batch", ["a", "b", "z", "ab", "ba", "az", "za"])
def test_an_earlier_years_weeks_start_no_wait(batch):
    # Uncovered work for 14 weeks in 2025, $20,384 of covered pay in 2026.
    # Home b enters 52 weeks for 2026: (52 - 14) * $392 * .005 = $74.48.
    # Home a enters none and z enters the default. Their weeks are unknown, so
    # all pay counts, as without history: $20,384 * .005 = $101.92.
    weeks = {"a": {}, "b": {"2026": 52}, "z": {"2026": 0}}
    owed = {"a": 101.92, "b": 74.48, "z": 101.92}
    people = {
        home: {
            "age": {"2026": 40},
            "employment_income": {"2025": 9_000, "2026": 20_384},
            "weeks_worked": {"2025": 14, **weeks[home]},
            "weekly_hours_worked_before_lsr": {"2025": 40, "2026": 20},
            COVERAGE: {"2025": "NOT_COVERED"},
        }
        for home in batch
    }
    homes = {
        home: {"members": [home], "state_code": {"2025": "HI", "2026": "HI"}}
        for home in batch
    }
    sim = Simulation(
        tax_benefit_system=SYSTEM, situation={"people": people, "households": homes}
    )
    assert sim.calculate(CONTRIBUTION, "2026") == pytest.approx(
        [owed[home] for home in batch], abs=TOLERANCE
    )


@pytest.mark.parametrize("entry", ["state_code", "state_name"])
@pytest.mark.parametrize(
    "start, state, owed",
    [
        ("2025-01", "HI", 140),
        ("2025-02", "HI", 140),
        ("2025-07", "HI", 140),
        ("2025-01", "TX", 42),
        ("2025-07", "TX", 140),
    ],
)
def test_state_from_a_later_month_counts_as_it_does_alone(entry, start, state, owed):
    # Each home has 20 weeks at $600 in 2025 and 20 at $1,400 in 2026.
    # Covered history: 20 * $1,400 * .005 = $140. A year in Texas waits 14
    # weeks: 6 * $1,400 * .005 = $42. Core gives calendar 2025 no state when
    # the entry starts after January, and without one the history is covered.
    dates = {"a": {"2025-01": "HI"}, "b": {start: state}}
    due = {"a": 140, "b": owed}
    for batch in ("a", "b", "ab", "ba"):
        people = {
            home: {
                "age": {"2026": 40},
                "employment_income": {"2025": 12_000, "2026": 28_000},
                "weeks_worked": {"2025": 20, "2026": 20},
                "weekly_hours_worked_before_lsr": {"2025": 40, "2026": 40},
            }
            for home in batch
        }
        homes = {
            home: {"members": [home], entry: {**dates[home], "2026": "HI"}}
            for home in batch
        }
        sim = Simulation(
            tax_benefit_system=SYSTEM, situation={"people": people, "households": homes}
        )
        assert sim.calculate(CONTRIBUTION, "2026") == pytest.approx(
            [due[home] for home in batch], abs=TOLERANCE
        ), batch


@pytest.mark.parametrize("year", [2004, 2026])
@pytest.mark.parametrize("reported, owed", [(False, 3), (True, 0)])
def test_state_axis_with_higher_priority_code(year, reported, owed):
    current, prior = str(year), str(year - 1)
    worker = {
        "age": {current: 40},
        "employment_income": {prior: 39_000, current: 600},
        "weeks_worked": {prior: 52, current: 1},
        "weekly_hours_worked_before_lsr": {prior: 40, current: 40},
        "state_payroll_premium_deduction_share": {current: 1},
    }
    homes = {
        key: {
            "members": [key],
            "state_name": {current: "HI"},
            "state_was_entered": {prior: key == "a"},
        }
        for key in ("a", "b")
    }
    homes["b"]["state_code"] = {prior: "HI"}
    if reported:
        homes["a"]["state_code"] = {prior: "CA"}
    axis = dict(name="state_name", index=1, period=prior, min=1, max=2, count=2)
    sim = Simulation(
        tax_benefit_system=SYSTEM,
        situation={
            "people": {"a": dict(worker), "b": dict(worker)},
            "households": homes,
            "axes": [[axis]],
        },
    )
    # The second home's code wins at both points. Only an explicit CA
    # excludes the first home's prior work. $600 * .005 = $3.
    assert sim.calculate(CONTRIBUTION, current) == pytest.approx([owed, 3, owed, 3])


@pytest.mark.parametrize(
    "field,date", [("state_fips", "2025"), ("state_name", "2025-01")]
)
def test_state_axes_record_years_without_rewriting_fields(field, date):
    from copy import deepcopy
    from policyengine_us.system import _normalize_household_states

    homes = {
        "a": {"state_was_entered": {"2025": True}},
        "b": {"state_code": {"2024": "HI"}, "state_was_entered": {"2025": False}},
    }
    axes = [
        [
            dict(name="state_name", index=1, period="2025"),
            dict(name=field, index=1, period=date),
        ]
    ]
    original = deepcopy((homes, axes))
    result = _normalize_household_states({}, homes, None, axes)
    assert result == {
        "a": {"state_was_entered": {"2024": False, "2025": False}},
        "b": {
            "state_code": {"2024": "HI"},
            "state_was_entered": {"2024": True, "2025": True},
        },
    }
    assert (homes, axes) == original
