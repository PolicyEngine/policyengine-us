"""Household checks of ``marginal_tax_rate_on_capital_gains``.

The capital gains realization response scales a person's long-term gains with
the change in this rate between baseline and reform policy
(``capital_gains_responses.py``), so it has to be the rate on long-term gains.
It used to raise ``capital_gains``, the sum of short- and long-term gains.
That reaches adjusted gross income but not net capital gain, so outside the
cases where taxable income was below net capital gain the rise was taxed as
ordinary income, and raising the top capital gains rate from 20% to 28% left
a top-bracket filer's measured rate unchanged.

Invariants, for 2026:

1. Statutory rate. A Texas single filer whose only income is long-term gains
   in the 15% or 20% bracket faces that bracket's rate (26 U.S.C. 1(h)(1)),
   plus the 3.8% net investment income tax once modified adjusted gross
   income passes its threshold (26 U.S.C. 1411), plus half that rate where
   each dollar of gains also removes 50 cents of alternative minimum tax
   exemption (26 U.S.C. 55(d)(2) and (d)(4)). Texas has no income tax.
2. Reform. With the top capital gains rate set to r, a top-bracket filer's
   rate moves by r less the baseline rate, both measured directly and through
   the behavioral response measurement branches. That holds until the tax at
   the capital gains rates would exceed the tax on all taxable income at the
   ordinary rates, which 26 U.S.C. 1(h)(1) then imposes instead: for r = 40%,
   a filer with $20 million of gains faces the 37% ordinary rate and one with
   $1 million still faces 40%.
3. Differential. The rate measured in a branch equals the finite difference
   between new simulations of the same households, across states, filing
   statuses, wages and gains, including households that give a
   ``capital_gains`` total as an input at construction. A total set after
   construction gives the rate of a household that gave the same total at
   construction. The new simulations use the same rise and keep each adult's
   choice of total or parts, so this checks the branch, not the size of the
   rise or that choice.
4. Order. With both elasticities set, requesting the capital gains response
   before the labor supply response gives the same measurements and both
   responses as the other order (shown for four Texas filers).
5. Rise. The rise in gains is at least $1,000, is $1,000 for households under
   $1 million, and survives float32 rounding to within 1.2e-4 of itself. This
   one is checked on the function alone.
6. Revenue peak. Under the semi-elasticity form with beta = 1/0.30, a Texas
   filer with $20 million of gains pays the most federal income tax at the
   top rate r where r + 3.8% = (1 - $545,500 / A) / beta, A being what they
   realize at r: about 25.2%, below the 30% a single-rate model gives. A
   simulation at that rate gives the realizations and tax of the closed form.

The filers in 1 and 2 have 0.1% of their gains, or $1,000 if more, added to
them, so a rate is exact only where that rise stays inside one bracket; the
examples keep clear of the bracket edges. The expectations for 2 also leave
out two narrow ranges of the top rate that ``top_bracket_rate`` does not
model (see ``TOP_RATES``). Fixed household examples of each
bracket, wages, joint filers, given ``capital_gains`` totals, an input given
for another year and a state cliff are YAML tests in ``tests/policy/baseline/household/
marginal_tax_rate_on_capital_gains.yaml``. These tests cover what YAML
cannot: properties over generated households, reforms read through the
behavioral response measurement branches, and the differential against new
simulations.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings, strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.variables.gov.simulation.capital_gains_responses import (
    CAPITAL_GAINS_MTR_MINIMUM_RISE,
    CAPITAL_GAINS_MTR_RELATIVE_RISE,
    capital_gains_mtr_rise,
)

YEAR = "2026"
AGE = 50
IRS = system.parameters(f"{YEAR}-01-01").gov.irs
CAPITAL_GAINS_RATES = [IRS.capital_gains.rates[bracket] for bracket in "123"]
STANDARD_DEDUCTION = IRS.deductions.standard.amount["SINGLE"]
# Long-term gains at which a single filer with no other income leaves the 0%
# and the 15% brackets.
FIFTEEN_PERCENT_START = int(
    STANDARD_DEDUCTION + IRS.capital_gains.thresholds["1"]["SINGLE"]
)
TWENTY_PERCENT_START = int(
    STANDARD_DEDUCTION + IRS.capital_gains.thresholds["2"]["SINGLE"]
)
ORDINARY_RATES = [IRS.income.bracket.rates[str(bracket)] for bracket in range(1, 8)]
ORDINARY_THRESHOLDS = [
    IRS.income.bracket.thresholds[str(bracket)]["SINGLE"] for bracket in range(1, 7)
]
TOP_ORDINARY_RATE = ORDINARY_RATES[-1]
NIIT = IRS.investment.net_investment_income_tax
AMT_EXEMPTION = IRS.income.amt.exemption
# The alternative minimum tax does not allow the standard deduction, so a
# filer owes it once the exemption has phased out to less than the standard
# deduction. From there until the exemption is gone, each dollar of gains
# removes ``phase_out.rate`` dollars of exemption, taxed at the gains rate.
AMT_PHASE_OUT_RATE = AMT_EXEMPTION.phase_out.rate
AMT_BINDS_FROM = (
    AMT_EXEMPTION.phase_out.start["SINGLE"]
    + (AMT_EXEMPTION.amount["SINGLE"] - STANDARD_DEDUCTION) / AMT_PHASE_OUT_RATE
)
AMT_EXEMPTION_GONE = (
    AMT_EXEMPTION.phase_out.start["SINGLE"]
    + AMT_EXEMPTION.amount["SINGLE"] / AMT_PHASE_OUT_RATE
)
RATE_EDGES = (
    FIFTEEN_PERCENT_START,
    NIIT.threshold["SINGLE"],
    TWENTY_PERCENT_START,
    AMT_BINDS_FROM,
    AMT_EXEMPTION_GONE,
)
# household_net_income is a float32, which resolves 2 ** -23 of its size, and
# the rise is at least 0.1% of it, so the difference alone resolves the rate
# to 1.2e-4. The tax itself is rounded along the way.
RATE_RESOLUTION = 2.5e-4
TOP_RATE = "gov.irs.capital_gains.rates.3"
REFORM_PERIOD = f"{YEAR}-01-01.{YEAR}-12-31"
TOP_BRACKET_GAINS = (1_000_000, 20_000_000, 100_000_000)
SIMULATION_SETTINGS = dict(
    deadline=None,
    derandomize=True,
    database=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


def statutory_rate(gains):
    """Federal rate on one more dollar of a single filer's only income."""
    if gains < FIFTEEN_PERCENT_START:
        rate = CAPITAL_GAINS_RATES[0]
    elif gains < TWENTY_PERCENT_START:
        rate = CAPITAL_GAINS_RATES[1]
    else:
        rate = CAPITAL_GAINS_RATES[2]
    net_investment_income_tax = NIIT.rate if gains > NIIT.threshold["SINGLE"] else 0
    alternative_minimum_tax = (
        AMT_PHASE_OUT_RATE * rate if AMT_BINDS_FROM < gains < AMT_EXEMPTION_GONE else 0
    )
    return rate + net_investment_income_tax + alternative_minimum_tax


def top_bracket_rate(gains, top_rate):
    """Regular tax rate on the next dollar of a top-bracket filer's gains.

    26 U.S.C. 1(h)(1): the tax "shall not exceed" the tax at the capital gains
    rates, so it is the smaller of that and the tax on all taxable income at
    the ordinary rates (Schedule D Tax Worksheet, line 47).
    """
    taxable_income = gains - STANDARD_DEDUCTION
    assert taxable_income > ORDINARY_THRESHOLDS[-1]
    tax_at_capital_gains_rates = CAPITAL_GAINS_RATES[1] * (
        TWENTY_PERCENT_START - FIFTEEN_PERCENT_START
    ) + top_rate * (gains - TWENTY_PERCENT_START)
    edges = [0, *ORDINARY_THRESHOLDS, taxable_income]
    tax_at_ordinary_rates = sum(
        rate * (upper - lower)
        for rate, lower, upper in zip(ORDINARY_RATES, edges, edges[1:])
    )
    if tax_at_capital_gains_rates < tax_at_ordinary_rates:
        return top_rate
    return TOP_ORDINARY_RATE


def clear_of_rate_edges(gains):
    rise = max(CAPITAL_GAINS_MTR_MINIMUM_RISE, CAPITAL_GAINS_MTR_RELATIVE_RISE * gains)
    return all(not edge - 2 * rise <= gains <= edge + rise for edge in RATE_EDGES)


def simulate(households, reform=None):
    """A simulation of ``households``, each a state and its adults.

    An adult is their wages and long-term gains, optionally followed by a
    ``capital_gains`` total given as an input. Two adults are married and file
    jointly.
    """
    situation = {
        key: {}
        for key in (
            "people",
            "tax_units",
            "marital_units",
            "families",
            "spm_units",
            "households",
        )
    }
    for index, (state, adults) in enumerate(households):
        members = []
        for adult, (wages, gains, *capital_gains) in enumerate(adults):
            name = f"adult_{index}_{adult}"
            members.append(name)
            situation["people"][name] = {
                "age": {YEAR: AGE},
                "employment_income": {YEAR: wages},
                "long_term_capital_gains": {YEAR: gains},
            }
            if capital_gains:
                situation["people"][name]["capital_gains"] = {YEAR: capital_gains[0]}
        for key in ("tax_units", "marital_units", "families", "spm_units"):
            situation[key][f"{key}_{index}"] = {"members": members}
        situation["households"][f"household_{index}"] = {
            "members": members,
            "state_name": {YEAR: state},
        }
    return Simulation(
        situation=situation, reform=reform, spm={"geography_kind": "national"}
    )


def texas_single_filers(gains):
    return [("TX", [(0, amount)]) for amount in gains]


def measured_rate(simulation):
    return simulation.calculate("marginal_tax_rate_on_capital_gains", YEAR)


def top_rate_reform(top_rate):
    return {TOP_RATE: {REFORM_PERIOD: top_rate}}


def test_statutory_rate_is_derived_from_the_2026_schedule():
    # The expectations below come from parameters; these pin what they are.
    assert CAPITAL_GAINS_RATES == [0, 0.15, 0.2]
    assert (FIFTEEN_PERCENT_START, TWENTY_PERCENT_START) == (65_550, 561_600)
    assert (NIIT.rate, NIIT.threshold["SINGLE"]) == (0.038, 200_000)
    assert (AMT_BINDS_FROM, AMT_EXEMPTION_GONE) == (648_000, 680_200)
    assert statutory_rate(100_000) == pytest.approx(0.15)
    assert statutory_rate(300_000) == pytest.approx(0.188)
    assert statutory_rate(660_000) == pytest.approx(0.338)
    assert statutory_rate(20_000_000) == pytest.approx(0.238)
    assert TOP_ORDINARY_RATE == 0.37
    assert top_bracket_rate(20_000_000, 0.3) == 0.3
    assert top_bracket_rate(1_000_000, 0.4) == 0.4
    assert top_bracket_rate(20_000_000, 0.4) == 0.37


@settings(max_examples=8, **SIMULATION_SETTINGS)
@given(
    gains=st.lists(
        st.one_of(
            st.integers(FIFTEEN_PERCENT_START, 800_000),
            st.integers(800_000, 3_000_000_000),
        ).filter(clear_of_rate_edges),
        min_size=1,
        max_size=12,
    )
)
def test_rate_on_long_term_gains_is_the_statutory_rate(gains):
    measured = measured_rate(simulate(texas_single_filers(gains)))

    expected = [statutory_rate(amount) for amount in gains]
    np.testing.assert_allclose(measured, expected, rtol=0, atol=RATE_RESOLUTION)


# Two ranges of the top rate are left out, where top_bracket_rate, which
# models only the 1(h)(1) limit, does not give every filer here their rate:
# - 28% to 29%. Once the tax at the capital gains rates passes the alternative
#   minimum tax's flat 26% and 28% computation, that computation is the
#   tentative minimum tax, and for a sliver of rates the filer still owes
#   alternative minimum tax and faces 28%: 28.38% to 28.40% with $20 million
#   of gains, 28.074% to 28.078% with $100 million.
# - 37% to 38%. The tax on all taxable income at the ordinary rates becomes
#   the smaller regular tax at 37.08% with $100 million of gains and 37.43%
#   with $20 million, and within the rise of that point the rate is a blend.
TOP_RATES = st.one_of(
    st.floats(CAPITAL_GAINS_RATES[2], 0.28),
    st.floats(0.29, TOP_ORDINARY_RATE),
    st.floats(0.38, 0.4),
)


@settings(max_examples=3, **SIMULATION_SETTINGS)
@given(top_rate=TOP_RATES)
def test_rate_follows_the_top_capital_gains_rate(top_rate):
    simulation = simulate(
        texas_single_filers(TOP_BRACKET_GAINS), reform=top_rate_reform(top_rate)
    )

    np.testing.assert_allclose(
        measured_rate(simulation),
        [top_bracket_rate(gains, top_rate) + NIIT.rate for gains in TOP_BRACKET_GAINS],
        rtol=0,
        atol=RATE_RESOLUTION,
    )


# The order test below covers a 28% top rate through the measurement
# branches; this covers 40%, above the top ordinary rate.
@pytest.mark.parametrize("top_rate", [0.4])
def test_measured_rate_change_is_the_statutory_change(top_rate):
    simulation = simulate(
        texas_single_filers(TOP_BRACKET_GAINS), reform=top_rate_reform(top_rate)
    )

    simulation.calculate("relative_capital_gains_mtr_change", YEAR)
    measurements = simulation._behavioral_response_measurements[YEAR]
    baseline_rate = measurements["baseline_capital_gains_mtr"]
    reform_rate = measurements["reform_capital_gains_mtr"]

    np.testing.assert_allclose(
        baseline_rate,
        CAPITAL_GAINS_RATES[2] + NIIT.rate,
        rtol=0,
        atol=RATE_RESOLUTION,
    )
    np.testing.assert_allclose(
        reform_rate - baseline_rate,
        [
            top_bracket_rate(gains, top_rate) - CAPITAL_GAINS_RATES[2]
            for gains in TOP_BRACKET_GAINS
        ],
        rtol=0,
        atol=2 * RATE_RESOLUTION,
    )


def fresh_simulation_rate(households):
    """The rate as a difference between new simulations of ``households``.

    The new simulations have the raised long-term gains as an input. Where
    any adult gives a ``capital_gains`` total, the simulation stores that
    variable for everyone (zero where not given), so the new simulations give
    every adult their stored total, raised by the same amount. They keep each
    adult's choice of total or parts from before the rise
    (``uses_entered_capital_gains``), so a stored zero that is raised does not
    replace that adult's own gains.
    """
    base = simulate(households)
    net_income = base.person.household("household_net_income", YEAR)
    gains = base.calculate("long_term_capital_gains", YEAR)
    capital_gains = base.calculate("capital_gains", YEAR)
    adult_index = base.calculate("adult_index_cg", YEAR)
    rise = capital_gains_mtr_rise(net_income, gains)
    gives_total = any(len(adult) > 2 for _, adults in households for adult in adults)
    rates = np.zeros_like(net_income)
    for index in (1, 2):
        raised = adult_index == index
        raised_gains = (gains + raised * rise).astype(np.float32)
        raised_capital_gains = (capital_gains + raised * rise).astype(np.float32)
        people = iter(zip(raised_gains.tolist(), raised_capital_gains.tolist()))
        higher_households = []
        for state, adults in households:
            higher_adults = []
            for wages, *_ in adults:
                person_gains, person_capital_gains = next(people)
                total = [person_capital_gains] if gives_total else []
                higher_adults.append((wages, person_gains, *total))
            higher_households.append((state, higher_adults))
        higher = simulate(higher_households)
        higher.set_input(
            "uses_entered_capital_gains",
            YEAR,
            base.calculate("uses_entered_capital_gains", YEAR),
        )
        increase = higher.person.household("household_net_income", YEAR) - net_income
        stored_rise = np.where(raised, raised_gains - gains, 1)
        rates += np.where(raised, 1 - increase / stored_rise, 0)
    return base, rates


WAGES = st.sampled_from([0, 20_000, 60_000, 250_000, 2_000_000])
GAINS = st.one_of(st.integers(-50_000, 700_000), st.integers(700_000, 200_000_000))
ADULT = st.one_of(
    st.tuples(WAGES, GAINS),
    # A capital_gains total given as an input, whether or not it is the sum
    # of the person's short- and long-term gains.
    st.tuples(WAGES, GAINS, st.integers(-50_000, 5_000_000)),
)


# capital_gains totals given as inputs: with long-term gains, without them,
# and for one spouse only, which stores a total of zero for the other.
@example(households=[("TX", [(0, 300_000, 300_000)]), ("TX", [(0, 0, 300_000)])])
@example(households=[("TX", [(0, 0), (0, 0, 0)])])
# A loss as a total in one household stores a total of zero in the other.
@example(households=[("TX", [(40_000, 0, -10_000)]), ("TX", [(250_000, 50_000)])])
@settings(max_examples=5, **SIMULATION_SETTINGS)
@given(
    households=st.lists(
        st.tuples(
            st.sampled_from(["TX", "CA", "NY", "MA", "PA"]),
            st.lists(ADULT, min_size=1, max_size=2),
        ),
        min_size=1,
        max_size=6,
    )
)
def test_branch_rate_matches_new_simulations(households):
    base, expected = fresh_simulation_rate(households)

    np.testing.assert_allclose(measured_rate(base), expected, rtol=0, atol=1e-6)


def test_rate_keeps_a_capital_gains_total_set_after_construction():
    # A total set through set_input after the simulation is built is not
    # among the construction inputs a branch keeps by name, so the branch
    # used to drop it and rebuild the total from long-term gains alone.
    gains, totals = [300_000, 0], [400_000, 300_000]
    late = simulate(texas_single_filers(gains))
    late.set_input("capital_gains", YEAR, np.array(totals, dtype=np.float32))
    given = simulate(
        [("TX", [(0, amount, total)]) for amount, total in zip(gains, totals)]
    )

    measured = measured_rate(late)

    np.testing.assert_allclose(measured, measured_rate(given), rtol=0, atol=1e-6)
    # Each total puts the rise in the 15% bracket, over the net investment
    # income tax threshold.
    np.testing.assert_allclose(
        measured, statutory_rate(300_000), rtol=0, atol=RATE_RESOLUTION
    )


def test_responses_and_measured_rates_do_not_depend_on_request_order():
    # Requested first, the capital gains response measures in branches made
    # outside the labor supply response's re-entry guard, so a program there
    # that reads hours (Texas child care does) used to calculate the labor
    # supply response, and its measurements, again: a CycleError.
    households = [
        # Taxable income of $93,900, so the last gains are taxed at 15%:
        # raising that rate moves this filer's realizations, and labor supply
        # through the income effect.
        ("TX", [(60_000, 50_000)]),
        # Top-bracket filers, whose rate follows the top rate.
        *texas_single_filers(TOP_BRACKET_GAINS),
    ]
    top_rate = 0.28
    reform = {
        "gov.irs.capital_gains.rates.2": {REFORM_PERIOD: 0.2},
        **top_rate_reform(top_rate),
        "gov.simulation.capital_gains_responses.elasticity": {REFORM_PERIOD: -0.7},
        "gov.simulation.labor_supply_responses.elasticities.income": {
            REFORM_PERIOD: -0.05
        },
        "gov.simulation.labor_supply_responses.elasticities.substitution.all": {
            REFORM_PERIOD: 0.25
        },
    }
    responses = [
        "capital_gains_behavioral_response",
        "labor_supply_behavioral_response",
    ]
    values, measurements = {}, {}
    for order in (responses, responses[::-1]):
        simulation = simulate(households, reform=reform)
        values[order[0]] = {
            response: simulation.calculate(response, YEAR) for response in order
        }
        measurements[order[0]] = simulation._behavioral_response_measurements[YEAR]

    # Through the measurement branches, the rates move as the statute does.
    # The raised 15% rate is below the top bracket, so it moves only the
    # first filer's rate; 28% is short of the AMT and ordinary-rate limits.
    capital_gains_first = measurements[responses[0]]
    baseline_rate = capital_gains_first["baseline_capital_gains_mtr"]
    reform_rate = capital_gains_first["reform_capital_gains_mtr"]
    top_baseline = CAPITAL_GAINS_RATES[2] + NIIT.rate
    np.testing.assert_allclose(
        baseline_rate,
        [CAPITAL_GAINS_RATES[1]] + [top_baseline] * len(TOP_BRACKET_GAINS),
        rtol=0,
        atol=RATE_RESOLUTION,
    )
    np.testing.assert_allclose(
        reform_rate - baseline_rate,
        [0.2 - CAPITAL_GAINS_RATES[1]]
        + [
            top_bracket_rate(gains, top_rate) - CAPITAL_GAINS_RATES[2]
            for gains in TOP_BRACKET_GAINS
        ],
        rtol=0,
        atol=2 * RATE_RESOLUTION,
    )
    # Either order gives the same measurements and responses.
    for key, value in capital_gains_first.items():
        np.testing.assert_allclose(
            value, measurements[responses[1]][key], rtol=1e-6, err_msg=key
        )
    for response in responses:
        np.testing.assert_allclose(
            values[responses[0]][response],
            values[responses[1]][response],
            rtol=1e-6,
            err_msg=response,
        )
    assert (values[responses[0]]["capital_gains_behavioral_response"] < 0).all()
    assert values[responses[0]]["labor_supply_behavioral_response"][0] != 0


FLOAT32_AMOUNT = st.floats(-(2.0**36), 2.0**36, width=32)


@settings(max_examples=300, deadline=None, derandomize=True, database=None)
@given(net_income=FLOAT32_AMOUNT, gains=FLOAT32_AMOUNT)
def test_rise_survives_float32_rounding(net_income, gains):
    net_income, gains = np.float32(net_income), np.float32(gains)

    rise = capital_gains_mtr_rise(net_income, gains)

    assert rise >= CAPITAL_GAINS_MTR_MINIMUM_RISE
    if max(abs(net_income), abs(gains)) <= 1_000_000:
        assert rise == CAPITAL_GAINS_MTR_MINIMUM_RISE
    stored_rise = np.float64(np.float32(gains + rise)) - np.float64(gains)
    assert stored_rise > 0
    # Rounding the raised gains moves them by at most half of 2 ** -23 of
    # their size, and the rise is at least 0.1% of the gains.
    assert abs(stored_rise - rise) <= 1.2e-4 * rise


SEMI_ELASTICITY = "gov.simulation.capital_gains_responses.semi_elasticity"
REVENUE_SEMI_ELASTICITY = 1 / 0.3
REVENUE_GAINS = 20_000_000
# Taxable income at which the top capital gains rate starts.
TOP_RATE_START = IRS.capital_gains.thresholds["2"]["SINGLE"]


def realizations_at(top_rate):
    """Gains a top-bracket filer realizes under the semi-elasticity form."""
    return REVENUE_GAINS * np.exp(
        -REVENUE_SEMI_ELASTICITY * (top_rate - CAPITAL_GAINS_RATES[2])
    )


def income_tax_on(realizations, top_rate):
    """Federal income tax of a single filer with only these long-term gains.

    The 15% bracket, the top rate on the rest and the net investment income
    tax. The top rate applies from ``TOP_RATE_START`` of gains, not of taxable
    income, because this filer also owes alternative minimum tax, which
    taxes the standard deduction at the top rate. That holds up to a top rate
    of about 28.4% with $20 million of gains, above the rates tested here,
    where the alternative minimum tax's flat 26% and 28% computation becomes
    the smaller.
    """
    return (
        CAPITAL_GAINS_RATES[1] * (TWENTY_PERCENT_START - FIFTEEN_PERCENT_START)
        + top_rate * (realizations - TOP_RATE_START)
        + NIIT.rate * (realizations - NIIT.threshold["SINGLE"])
    )


def revenue_maximizing_top_rate():
    """Top rate at which ``income_tax_on(realizations_at(r), r)`` peaks.

    Its derivative in r is A - T - b * A * (r + n), for realizations A,
    ``TOP_RATE_START`` T, semi-elasticity b and net investment income tax
    rate n, so the peak is where r + n = (1 - T / A) / b. A falls as r rises,
    so the derivative has one root.
    """
    low, high = CAPITAL_GAINS_RATES[2], TOP_ORDINARY_RATE
    for _ in range(60):
        top_rate = (low + high) / 2
        realizations = realizations_at(top_rate)
        slope = (
            realizations
            - TOP_RATE_START
            - REVENUE_SEMI_ELASTICITY * realizations * (top_rate + NIIT.rate)
        )
        low, high = (top_rate, high) if slope > 0 else (low, top_rate)
    return top_rate


def test_federal_income_tax_peaks_at_the_revenue_maximizing_top_rate():
    peak = revenue_maximizing_top_rate()
    # 1 / semi-elasticity is 30%. The net investment income tax takes 3.8
    # points of it and the gains taxed below the top rate about 1 more.
    assert peak == pytest.approx(0.252, abs=0.0005)

    revenue = [
        income_tax_on(realizations_at(top_rate), top_rate)
        for top_rate in (peak - 0.025, peak, peak + 0.025)
    ]
    assert revenue[1] > max(revenue[0], revenue[2])

    # The household's realizations and tax at the peak are the closed form's.
    # They are at the neighbouring top rates too, since there the measured
    # rate follows the top rate (test_rate_follows_the_top_capital_gains_rate)
    # and the response is the semi-elasticity form of the measured change.
    # That does not hold at every top rate: not in the alternative minimum tax
    # sliver just above 28%, nor past the 1(h)(1) cap near 37%. A simulation
    # takes about 70 s in CI, so the test simulates the peak only.
    simulation = simulate(
        texas_single_filers([REVENUE_GAINS]),
        reform={
            **top_rate_reform(peak),
            SEMI_ELASTICITY: {REFORM_PERIOD: REVENUE_SEMI_ELASTICITY},
        },
    )
    realizations = simulation.calculate("long_term_capital_gains", YEAR)[0]
    # The response sees the statutory change in the rate.
    assert realizations == pytest.approx(
        realizations_at(peak), rel=REVENUE_SEMI_ELASTICITY * 2 * RATE_RESOLUTION
    )
    assert simulation.calculate("income_tax", YEAR)[0] == pytest.approx(
        income_tax_on(realizations, peak), abs=25
    )
