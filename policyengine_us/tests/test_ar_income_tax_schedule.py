"""Arkansas regular income tax schedule: differential and invariant tests.

`ar_main_income_tax` (the bracket formula that `ar_regular_income_tax` applies
at Regular Income Tax Table row midpoints for the indiv and joint tax variables
and `ar_uses_low_income_tax_tables`) has two paths:

- Years with a published DFA Indexed Tax Brackets card (2021-2025) compute
  `rate.calc(ti) * ti - reduction.calc(ti)` from two single_amount scales
  whose rows are shared across years, so a mis-keyed row in one year's column
  (a skipped DFA row, an ignored asterisked two-row range, a duplicated
  threshold) silently shifts every later bracket.
- Later years apply the statutory tables of A.C.A. 26-51-201(a)(4) (Act 1 of
  2026): (A) marginal rates up to the high-income threshold, and above it the
  (B) marginal rates less the (C) bracket adjustment. Under
  26-51-201(a)(5) and (d)(1), the secretary adjusts every bracket bound each
  year and rounds it to the nearest $100. The (C) dollar amounts stay fixed.
  The reduction is derived from the same indexed tables, so it moves with
  the thresholds (a stored reduction would not).

Differential tests compare every integer taxable income against an
independent transcription of each year's source:

- 2021-2025: DFA Indexed Tax Brackets cards, e.g.
  https://www.dfa.arkansas.gov/wp-content/uploads/2025_TaxBrackets.pdf#page=1
  Rows from the top of the flat rate bracket upward form a $100 ladder whose
  minus adjustment falls $10 per row. Asterisked rows span $200, so the next
  row's start is skipped.
- 2026-2035: Act 1 of 2026's (1st Extraordinary Session) A.C.A.
  26-51-201(a)(4) tables with each preceding rounded bound adjusted annually
  by Arkansas's capped CPI-U increase. PolicyEngine selects 2026 as the
  first adjustment year, following its recorded reading and DFA's
  2022-2024 cards. DFA's 2026 withholding formula retains unindexed bounds.
  DFA rounded exact $50 ties down in its 2022 and 2024 cards.

Invariants:
- reduction.yaml rows carry strictly increasing finite thresholds, with every
  .inf row after them (published years).
- At every integer taxable income, tax is non-negative and never falls as
  income rises (2021-2040, 2050, 2075, 2100), except where the statute's own
  (A) and (B)-(C) tables meet. In Act 1's unindexed tables that seam drops:
  (a)(4)(A) taxes $94,700 at $3,136.70, while (a)(4)(B) less the $290
  (a)(4)(C) adjustment taxes $94,701 at $3,134.04. Indexing moves the seam
  to the indexed threshold, the only place tax may fall.
- The (C) ladder starts at the high-income threshold, its bounds strictly
  increase, and its amounts stay Act 1's $290-$10 steps; the (B) top rate
  equals the (A) top rate (2026-2040, 2050, 2075, 2100).
- Property tests over random tables: the derived (A) tax equals
  rate x income - the sum of (rate step x row start), is continuous at every
  row start, and tax never falls within either regime.
- A reform to the rate table in a projected year keeps tax from falling
  anywhere except where (A) meets (B)-(C), because the reduction is derived
  rather than stored.

`ar_regular_income_tax` reproduces published Regular Income Tax Table rows for
2014-2025, switches to the formula at each year's table threshold, and below
it gives whole dollars that change only at a row start.
"""

from types import SimpleNamespace

import numpy as np
import pytest
from policyengine_core.taxscales import MarginalRateTaxScale, SingleAmountTaxScale

from policyengine_us.system import system
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    ar_main_income_tax,
    ar_regular_income_tax,
)

P = system.parameters.gov.states.ar.tax.income.rates.main
CPI_U = system.parameters.gov.bls.cpi.cpi_u
UPRATING_CAP = system.parameters.gov.states.ar.tax.income.uprating_cap
PUBLISHED_YEARS = range(2021, 2026)
SOURCE_YEARS = range(2021, 2036)
LONG_RUN_YEARS = [2050, 2075, 2100]
INVARIANT_YEARS = list(range(2021, 2041)) + LONG_RUN_YEARS
DERIVED_YEARS = list(range(2026, 2041)) + LONG_RUN_YEARS
TAXABLE_INCOME = np.concatenate(
    [np.arange(0, 150_001, dtype=float), [250_000.0, 1_000_000.0]]
)


def ladder(first_threshold, last_threshold, first_adjustment, wide_rows=()):
    """$100 rows from first to last threshold, $10 less adjustment per row.

    `wide_rows` are the starts of asterisked rows that span $200.
    """
    skipped = {start + 100 for start in wide_rows}
    starts = [
        t for t in range(first_threshold, last_threshold + 1, 100) if t not in skipped
    ]
    return [(t, first_adjustment - 10 * k) for k, t in enumerate(starts)]


# (From, rate, minus adjustment) as printed on each DFA card.
DFA_CARDS = {
    2021: [
        (0, 0, 0),
        (4_800, 0.02, 95.98),
        (9_500, 0.03, 190.97),
        (14_300, 0.034, 248.17),
        (23_600, 0.05, 439.96),
        (39_700, 0.059, 797.25),
        (84_501, 0.059, 687.50),
        (85_501, 0.059, 587.50),
        (86_501, 0.059, 487.50),
        (87_901, 0.059, 387.50),
        (89_001, 0.059, 287.50),
        (90_101, 0.059, 247.50),
    ],
    2022: [
        (0, 0, 0),
        (5_100, 0.02, 101.98),
        (10_300, 0.03, 204.97),
        (14_700, 0.034, 263.77),
        (24_300, 0.049, 628.25),
    ]
    + [
        (t, 0.049, a)
        for t, a in ladder(87_001, 91_801, 627.20, wide_rows=(87_401, 90_901))
    ],
    2023: [
        (0, 0, 0),
        (5_300, 0.02, 105.98),
        (10_600, 0.03, 211.97),
        (15_100, 0.034, 272.37),
        (25_000, 0.047, 597.35),
    ]
    + [
        (t, 0.047, a)
        for t, a in ladder(89_601, 94_201, 583.70, wide_rows=(90_001, 90_901, 93_601))
    ],
    2024: [
        (0, 0, 0),
        (5_500, 0.02, 109.98),
        (10_900, 0.03, 218.97),
        (15_600, 0.034, 281.37),
        (25_700, 0.039, 409.86),
    ]
    + [(t, 0.039, a) for t, a in ladder(92_301, 95_501, 397.40, wide_rows=(94_301,))],
    2025: [
        (0, 0, 0),
        (5_600, 0.02, 111.98),
        (11_200, 0.03, 223.97),
        (16_000, 0.034, 287.97),
        (26_400, 0.039, 419.96),
    ]
    + [(t, 0.039, a) for t, a in ladder(94_701, 97_801, 399.30)]
    # The 2025 card's last line: "For $100,001 and over, $3,809 + 3.9% of the
    # excess over $100,000", i.e. 3.9% x income - $91.00.
    + [(100_001, 0.039, 91.00)],
    # The model derives 2026 from the indexed statutory tables, not this card.
    2026: [
        (0, 0, 0),
        (5_800, 0.02, 115.98),
        (11_500, 0.03, 230.97),
        (16_500, 0.034, 296.97),
        (27_200, 0.037, 378.56),
    ]
    + [(t, 0.037, a) for t, a in ladder(97_501, 100_401, 371.60)],
}


def card_tax(year, ti):
    rows = DFA_CARDS[year]
    starts = np.array([r[0] for r in rows])
    i = np.searchsorted(starts, ti, side="right") - 1
    rate = np.array([r[1] for r in rows])[i]
    adjustment = np.array([r[2] for r in rows])[i]
    return rate * ti - adjustment


def act_1_of_2026_tax(ti):
    # (a)(4)(A), net income <= $94,700: marginal rates from each row's "From".
    low = sum(
        rate * np.clip(ti - start, 0, end - start)
        for start, end, rate in [
            (5_600, 11_200, 0.02),
            (11_200, 16_000, 0.03),
            (16_000, 26_400, 0.034),
            (26_400, np.inf, 0.037),
        ]
    )
    # (a)(4)(B), net income > $94,700: 2% on the first $4,700, 3.7% above.
    high = 0.02 * 4_700 + 0.037 * (ti - 4_700)
    # (a)(4)(C): $290 at $94,701-$94,800, $10 less per $100, $0 from $97,601.
    step = np.floor((np.ceil(ti) - 94_701) / 100)
    high -= np.where(ti <= 97_600, 290 - 10 * step, 0)
    return np.where(ti <= 94_700, low, high)


# Act 1 of 2026, A.C.A. 26-51-201(a)(4): (A) row starts and rates; the
# (A)/(B) threshold; the top of (B)'s 2% row; and each (C) row as the bound it
# starts above ("From" - 1) with its bracket adjustment amount.
ACT_1_TABLE_A = [(5_600, 0.02), (11_200, 0.03), (16_000, 0.034), (26_400, 0.037)]
ACT_1_THRESHOLD = 94_700
ACT_1_TABLE_B_2_PERCENT_TOP = 4_700
ACT_1_LADDER = [(94_700 + 100 * k, 290 - 10 * k) for k in range(29)] + [(97_600, 0)]


def nearest_100(amount):
    # 26-51-201(d)(1): "rounding to the nearest one hundred dollars ($100)".
    # The statute names no tie rule; DFA rounded both observed exact $50
    # ties down (2022: $5,150 to $5,100; 2024: $25,750 to $25,700).
    hundreds = round(amount / 100, 6)
    return (np.floor(hundreds) + (hundreds - np.floor(hundreds) > 0.5)) * 100


def indexed_act_1_of_2026_tax(year, ti):
    """Adjust preceding rounded bounds annually, first in 2026."""

    def calendar_cpi(calendar_year):
        months = [(calendar_year - 1, month) for month in range(9, 13)] + [
            (calendar_year, month) for month in range(1, 9)
        ]
        return np.mean([CPI_U(f"{year}-{month:02d}-01") for year, month in months])

    annual_factors = [
        1
        + min(
            UPRATING_CAP(f"{adjustment_year}-01-01"),
            max(
                calendar_cpi(adjustment_year) / calendar_cpi(adjustment_year - 1) - 1, 0
            ),
        )
        for adjustment_year in range(2026, year + 1)
    ]
    return act_1_of_2026_tax_at(annual_factors, ti)


def act_1_of_2026_tax_at(factor, ti):
    """Apply one factor or a sequence of annual factors to each bound."""

    def adjusted_bound(bound):
        for annual_factor in np.atleast_1d(factor):
            bound = nearest_100(bound * annual_factor)
        return bound

    starts = [adjusted_bound(start) for start, _ in ACT_1_TABLE_A]
    ends = starts[1:] + [np.inf]
    rates = [rate for _, rate in ACT_1_TABLE_A]
    table_a = sum(
        rate * np.clip(ti - start, 0, end - start)
        for start, end, rate in zip(starts, ends, rates)
    )
    top_2_percent = adjusted_bound(ACT_1_TABLE_B_2_PERCENT_TOP)
    table_b = 0.02 * np.minimum(ti, top_2_percent) + 0.037 * np.maximum(
        ti - top_2_percent, 0
    )
    bounds = np.array([adjusted_bound(bound) for bound, _ in ACT_1_LADDER])
    amounts = np.array([amount for _, amount in ACT_1_LADDER])
    # Row k covers income above bounds[k] up to and including bounds[k + 1].
    row = np.searchsorted(bounds, ti, side="left") - 1
    adjustment = np.where(row >= 0, amounts[np.maximum(row, 0)], 0)
    threshold = adjusted_bound(ACT_1_THRESHOLD)
    return np.where(ti <= threshold, table_a, table_b - adjustment)


def model_tax(year, ti, parameters=P):
    return ar_main_income_tax(ti, parameters(f"{year}-01-01"))


def source_tax(year, ti):
    if year in PUBLISHED_YEARS:
        return card_tax(year, ti)
    return indexed_act_1_of_2026_tax(year, ti)


@pytest.mark.parametrize("year", SOURCE_YEARS)
def test_ar_schedule_matches_source_at_every_integer_income(year):
    diff = model_tax(year, TAXABLE_INCOME) - source_tax(year, TAXABLE_INCOME)
    bad = np.flatnonzero(np.abs(diff) > 0.005)
    assert bad.size == 0, (
        f"{year}: {bad.size} incomes differ from the source, first at "
        f"{TAXABLE_INCOME[bad[0]]:,.0f} (model - source = {diff[bad[0]]:+.2f})"
    )


def test_ar_indexed_reference_with_no_increase_is_act_1_of_2026():
    diff = act_1_of_2026_tax_at(1, TAXABLE_INCOME) - act_1_of_2026_tax(TAXABLE_INCOME)
    assert np.abs(diff).max() < 1e-6


def test_ar_reduction_records_the_2026_card():
    instant = "2026-01-01"
    recorded = [
        (bracket.threshold(instant), bracket.amount(instant))
        for bracket in P.reduction.brackets
        if bracket.threshold(instant) < np.inf
    ]
    published = [(start, adjustment) for start, _, adjustment in DFA_CARDS[2026]]
    assert len(recorded) == len(published)
    assert np.allclose(recorded, published)


def test_ar_2026_schedule_differs_from_the_card_only_as_the_steps_do():
    # The card's rows above $97,500 stay $100 apart. Each bound adjusted and
    # rounded on its own (26-51-201(d)(1)) puts the fifth row at $98,000, not
    # $97,900, and every later row $100 higher too.
    ti = TAXABLE_INCOME
    diff = model_tax(2026, ti) - card_tax(2026, ti)
    steps = (ti > 97_900) & (ti <= 100_500)
    assert np.allclose(diff[steps], -10)
    assert np.abs(diff[~steps]).max() < 0.05


def test_ar_published_reduction_applies_through_2025_only():
    assert [
        bool(P.use_published_reduction(f"{y}-01-01")) for y in range(2021, 2028)
    ] == [True] * 5 + [False] * 2


@pytest.mark.parametrize("year", [2000, 2013])
def test_ar_schedule_before_modeled_years_still_computes(year):
    # rate.yaml starts in 2014; earlier years must not hit the statutory path,
    # whose parameters start in 2026. This covers ar_main_income_tax only:
    # ar_regular_income_tax reads the tax_table parameters, which start with
    # the 2014 table, so it raises for earlier years (see its docstring).
    assert bool(P.use_published_reduction(f"{year}-01-01"))
    assert (model_tax(year, TAXABLE_INCOME) == 0).all()


# {income: change in tax from income to income + 1} where the source itself
# makes tax fall: A.C.A. 26-51-201(a)(4)(A) vs (a)(4)(B)-(C), Act 1 of 2026.
# In 2025 the DFA card's own rules meet at $100,000: its $89.30 row taxes
# $100,000 at $3,810.70, and its "$100,001 and over" rule taxes $100,001 at
# $3,809.04. (The card's table is computed at row midpoints, where the
# 99,901-100,001 row is $3,809; the model uses exact incomes.)
STATUTORY_DROPS = {2025: {100_000: -1.66}}


def invariant_grid(year):
    # Every integer up to well past the (C) ladder, which indexing moves up.
    top = 150_000
    if year not in PUBLISHED_YEARS:
        top = max(top, int(1.6 * P.high_income.threshold(f"{year}-01-01")))
    extra = [x for x in (250_000.0, 1_000_000.0, 1e7) if x > top]
    return np.concatenate([np.arange(0, top + 1, dtype=float), extra])


@pytest.mark.parametrize("year", INVARIANT_YEARS)
def test_ar_schedule_tax_is_nonnegative_and_nondecreasing(year):
    ti = invariant_grid(year)
    tax = model_tax(year, ti)
    assert tax.min() >= -1e-9
    change = np.diff(tax)
    falls = {
        int(ti[i]): round(float(change[i]), 2) for i in np.flatnonzero(change < -1e-9)
    }
    if year in STATUTORY_DROPS or year in PUBLISHED_YEARS:
        assert falls == STATUTORY_DROPS.get(year, {})
    else:
        # Only where the statute's (A) and (B)-(C) tables meet.
        seam = P.high_income.threshold(f"{year}-01-01")
        assert set(falls) <= {seam}, falls


@pytest.mark.parametrize("year", PUBLISHED_YEARS)
def test_ar_reduction_rows_have_strictly_increasing_thresholds(year):
    # Read each YAML row's own threshold: the loaded scale can't show a
    # mis-keyed row, because add_bracket sorts thresholds and sums the amounts
    # of duplicates.
    instant = f"{year}-01-01"
    thresholds = [bracket.threshold(instant) for bracket in P.reduction.brackets]
    finite = [t for t in thresholds if t < np.inf]
    assert thresholds[: len(finite)] == finite, thresholds
    assert all(a < b for a, b in zip(finite, finite[1:])), finite


@pytest.mark.parametrize("year", DERIVED_YEARS)
def test_ar_bracket_adjustment_ladder_follows_the_indexed_threshold(year):
    # Read each YAML row, as above: the loaded scale would hide a duplicate.
    instant = f"{year}-01-01"
    rows = P.high_income.bracket_adjustment.brackets
    bounds = [row.threshold(instant) for row in rows]
    amounts = [row.amount(instant) for row in rows]
    assert bounds[0] == P.high_income.threshold(instant)
    widths = np.diff(bounds)
    assert (widths >= 100).all() and (widths % 100 == 0).all(), bounds
    assert amounts == [amount for _, amount in ACT_1_LADDER]


@pytest.mark.parametrize("year", DERIVED_YEARS)
def test_ar_high_income_top_rate_matches_rate_table(year):
    p = P(f"{year}-01-01")
    finite_rates = [
        rate
        for threshold, rate in zip(p.rate.thresholds, p.rate.amounts)
        if threshold < np.inf
    ]
    assert p.high_income.rate.rates[-1] == finite_rates[-1]


def random_statutory_tables(rng):
    """Random (A), (B) and (C) tables shaped like 26-51-201(a)(4)."""
    starts = np.sort(rng.choice(np.arange(1, 500), rng.integers(1, 7), replace=False))
    table_a = SingleAmountTaxScale()
    table_a.add_bracket(0, 0)
    for start, rate in zip(100 * starts, np.sort(rng.uniform(0, 0.1, starts.size))):
        table_a.add_bracket(int(start), float(rate))
    threshold = 100 * int(starts[-1] + rng.integers(1, 1_000))
    table_b = MarginalRateTaxScale()
    low_rate, high_rate = np.sort(rng.uniform(0, 0.1, 2))
    table_b.add_bracket(0, float(low_rate))
    table_b.add_bracket(100 * int(rng.integers(1, threshold // 100)), float(high_rate))
    rows = int(rng.integers(1, 40))
    bounds = threshold + np.concatenate([[0], np.cumsum(rng.choice([100, 200], rows))])
    amounts = np.append(np.sort(rng.uniform(0, 500, rows))[::-1], 0)
    ladder = SingleAmountTaxScale()
    for bound, amount in zip(bounds, amounts):
        ladder.add_bracket(int(bound), float(amount))
    return SimpleNamespace(
        use_published_reduction=False,
        rate=table_a,
        high_income=SimpleNamespace(
            threshold=threshold, rate=table_b, bracket_adjustment=ladder
        ),
    )


@pytest.mark.parametrize("seed", range(200))
def test_ar_derived_schedule_properties_on_random_tables(seed):
    p = random_statutory_tables(np.random.default_rng(seed))
    threshold = p.high_income.threshold
    ti = np.arange(0, threshold + 10_000, dtype=float)
    tax = ar_main_income_tax(ti, p)
    table_a = ti <= threshold
    # The derived (A) tax is the card form: rate x income minus the reduction
    # that the indexed row starts imply.
    starts = np.array(p.rate.thresholds)
    steps = np.diff(p.rate.amounts, prepend=0)
    reduction = (steps * starts * (ti[:, None] >= starts)).sum(axis=1)
    card_form = p.rate.calc(ti) * ti - reduction
    assert np.abs(tax[table_a] - card_form[table_a]).max() < 1e-9
    # Continuous at every (A) row start: the step there is the prior rate.
    for start, prior_rate in zip(starts[1:], p.rate.amounts[:-1]):
        if 0 < start <= threshold:
            step = tax[int(start)] - tax[int(start) - 1]
            assert abs(step - prior_rate) < 1e-9
    # (A) is never negative. Above the threshold that depends on the (C)
    # amounts being small next to the (B) tax, which the statute's are (checked
    # per year above) but random ones need not be. Neither regime ever falls.
    assert tax[table_a].min() >= -1e-9
    change = np.diff(tax)
    within_regime = table_a[1:] == table_a[:-1]
    assert (change[within_regime] >= -1e-9).all()


def test_ar_rate_table_reform_keeps_projected_tax_from_falling():
    # A stored 2027 reduction would ignore this reform and make tax fall at
    # the moved bounds; the derived one follows it.
    reformed = P.clone()
    reformed.rate.brackets[1].threshold.update(period="year:2027-01-01:1", value=7_000)
    reformed.rate.brackets[4].amount.update(period="year:2027-01-01:1", value=0.035)
    reformed.high_income.rate.brackets[1].rate.update(
        period="year:2027-01-01:1", value=0.035
    )
    ti = np.arange(0, 150_001, dtype=float)
    tax = model_tax(2027, ti, reformed)
    assert tax[7_000] == pytest.approx(0)
    assert tax[7_100] == pytest.approx(2)
    change = np.diff(tax)
    falls = ti[:-1][change < -1e-9]
    seam = reformed.high_income.threshold("2027-01-01")
    assert set(falls) <= {seam}, falls


# Regular Income Tax Table: below the table threshold, filers look up their net
# taxable income in $100 rows ("As Much As" / "But Less Than"), each computed
# at the row midpoint and rounded to whole dollars. Rows start $1 above the
# hundred from $75,000. Transcribed from each year's DFA table; the last
# element of each row is the file page.
TAX_TABLE_SOURCES = {
    2014: "https://www.dfa.arkansas.gov/wp-content/uploads/LongBookwTaxTables_2014.pdf",
    2015: "https://www.dfa.arkansas.gov/wp-content/uploads/TaxTables_2015.pdf",
    2016: "https://www.dfa.arkansas.gov/wp-content/uploads/LongBookwTaxTables_2016.pdf",
    2017: "https://www.dfa.arkansas.gov/wp-content/uploads/AR1000FandAR1000NRInstructions.pdf",
    2018: "https://www.dfa.arkansas.gov/wp-content/uploads/2018_Final_TaxTable_with_Cover_Sheet.pdf",
    **{
        year: f"https://www.dfa.arkansas.gov/wp-content/uploads/{year}_AR1000F_and_AR1000NR_Instructions.pdf"
        for year in range(2019, 2026)
    },
    2026: "https://www.dfa.arkansas.gov/wp-content/uploads/2026_TaxTables.pdf",
}
# (As Much As, But Less Than, tax, file page). 2021 rounds its 50-cent
# midpoints up ($40,250: $1,577.50 -> $1,578); 2022 and 2023 round them down
# ($24,750: $584.50 -> $584; $34,550: $1,026.50 -> $1,026).
TAX_TABLE_ROWS = {
    2014: [(100, 200, 1, 28), (35_000, 35_100, 1_509, 30), (49_900, 50_000, 2_552, 30)],
    2015: [(100, 200, 1, 4), (35_000, 35_100, 1_507, 6), (49_900, 50_000, 2_547, 6)],
    2016: [
        (100, 200, 1, 46),
        (35_000, 35_100, 1_369, 48),
        (74_900, 75_001, 3_762, 50),
        (75_001, 75_101, 3_829, 50),
        (85_901, 86_001, 5_021, 50),
    ],
    2017: [
        (100, 200, 1, 46),
        (35_000, 35_100, 1_356, 48),
        (74_900, 75_001, 3_737, 50),
        (75_001, 75_101, 3_743, 50),
        (85_901, 86_001, 4_990, 50),
    ],
    2018: [
        (100, 200, 1, 4),
        (35_000, 35_100, 1_347, 6),
        (74_900, 75_001, 3_719, 8),
        (75_001, 75_101, 3_725, 8),
        (85_901, 86_001, 4_968, 8),
    ],
    2019: [
        (4_600, 4_700, 1, 28),
        (35_000, 35_100, 1_331, 29),
        (74_900, 75_001, 3_697, 31),
        (75_001, 75_101, 3_703, 31),
        (86_901, 87_001, 5_018, 32),
    ],
    2020: [
        (4_700, 4_800, 1, 28),
        (35_000, 35_100, 1_325, 29),
        (74_900, 75_001, 3_648, 31),
        (75_001, 75_101, 3_654, 31),
        (87_901, 88_001, 4_989, 32),
    ],
    2021: [
        (4_800, 4_900, 1, 28),
        (35_000, 35_100, 1_313, 29),
        (40_200, 40_300, 1_578, 30),
        (74_900, 75_001, 3_625, 31),
        (75_001, 75_101, 3_631, 31),
        (90_901, 91_001, 5_119, 32),
    ],
    2022: [
        (5_100, 5_200, 1, 31),
        (24_700, 24_800, 584, 32),
        (35_000, 35_100, 1_089, 32),
        (74_900, 75_001, 3_044, 34),
        (75_001, 75_101, 3_049, 34),
        (93_901, 94_001, 4_436, 35),
    ],
    2023: [
        (5_300, 5_400, 1, 31),
        (34_500, 34_600, 1_026, 32),
        (35_000, 35_100, 1_050, 32),
        (74_900, 75_001, 2_925, 34),
        (75_001, 75_101, 2_930, 34),
        (99_901, 100_001, 4_544, 35),
    ],
    2024: [
        (5_500, 5_600, 1, 30),
        (35_000, 35_100, 957, 31),
        (35_100, 35_200, 961, 31),
        (74_900, 75_001, 2_513, 33),
        (75_001, 75_101, 2_517, 33),
        (99_901, 100_001, 3_811, 34),
    ],
    2025: [
        (5_600, 5_700, 1, 30),
        (35_000, 35_100, 947, 31),
        (74_900, 75_001, 2_503, 33),
        (75_001, 75_101, 2_507, 33),
        (99_901, 100_001, 3_809, 34),
    ],
    2026: [
        (5_800, 5_900, 1, 4),
        (35_000, 35_100, 918, 5),
        (74_900, 75_001, 2_395, 7),
        (97_801, 97_901, 3_279, 8),
    ],
}
# The 2026 table's last row. The model gives $10 less there (see
# test_ar_2026_schedule_differs_from_the_card_only_as_the_steps_do).
LAST_2026_TABLE_ROW = (100_401, 100_501, 3_635, 8)


@pytest.mark.parametrize(
    "year, low, high, tax, page",
    [(year, *row) for year, rows in TAX_TABLE_ROWS.items() for row in rows],
)
def test_ar_regular_income_tax_matches_published_table_rows(year, low, high, tax, page):
    incomes = np.array([low, (low + high) / 2, high - 1, high - 0.01], dtype=float)
    model = ar_regular_income_tax(incomes, P(f"{year}-01-01"))
    assert (model == tax).all(), (
        f"{TAX_TABLE_SOURCES[year]}#page={page}: row {low:,}-{high:,} is {tax:,}, "
        f"model gives {model}"
    )


@pytest.mark.parametrize("year", range(2014, 2027))
def test_ar_regular_income_tax_table_threshold_is_the_last_published_row(year):
    # The last row's "But Less Than" bound is where the formula takes over.
    p = P(f"{year}-01-01")
    last_row = LAST_2026_TABLE_ROW if year == 2026 else TAX_TABLE_ROWS[year][-1]
    assert p.tax_table.threshold == last_row[1]
    at_and_above = np.array([0, 0.5, 10_000]) + p.tax_table.threshold
    assert np.allclose(
        ar_regular_income_tax(at_and_above, p), ar_main_income_tax(at_and_above, p)
    )


@pytest.mark.parametrize("year", list(range(2014, 2036)))
def test_ar_regular_income_tax_is_whole_dollars_constant_within_each_table_row(year):
    p = P(f"{year}-01-01")
    threshold = p.tax_table.threshold
    ti = np.arange(0, threshold, 0.25)
    tax = ar_regular_income_tax(ti, p)
    assert (tax == np.round(tax)).all()
    # Tax changes only at a row start: a multiple of $100, plus $1 from $75,000.
    changes = ti[1:][np.diff(tax) != 0]
    offset = p.tax_table.band_offset.calc(changes)
    row_start = (changes - offset) % p.tax_table.band_width == 0
    # The one row wider than $100 ($74,900 to $75,001) is evaluated at
    # midpoints a dollar apart on either side of $75,000, which can round
    # differently.
    offset_start = np.isin(changes, p.tax_table.band_offset.thresholds[1:])
    assert (row_start | offset_start).all(), changes
