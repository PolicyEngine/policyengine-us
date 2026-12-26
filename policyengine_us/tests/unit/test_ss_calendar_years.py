"""The Social Security calculator takes years from 1900 to 2200."""

from datetime import date
from decimal import Decimal
from fractions import Fraction
from types import SimpleNamespace

import numpy as np
import pytest

from policyengine_us.tools.social_security.history import (
    EarningsHistory,
    EarningsRecord,
    HistoryParameters,
    computation_years,
    compute_history,
)
from policyengine_us.tools.social_security.household import (
    SuppliedRecord,
    calculate_year,
    claiming_factor,
    claiming_factor_at,
    month_number,
    month_string,
)

RANGE = "between 1900 and 2200"
FORMAT = "must have YYYY-MM format"


@pytest.mark.parametrize("month", ["1899-12", "2201-01", "26-09"])
def test_month_outside_the_range_is_refused(month):
    with pytest.raises(ValueError, match=RANGE):
        month_number(month)
    with pytest.raises(ValueError, match=RANGE):
        claiming_factor(date(1960, 1, 15), month)
    record = SuppliedRecord(
        source="aime",
        worker_id="a",
        birth_date=date(1960, 1, 15),
        entitlement_month=month,
        insured=True,
        eligibility_year=2022,
    )
    with pytest.raises(ValueError, match=RANGE):
        record.benchmark()


@pytest.mark.parametrize("month", ["1900-01", "2200-12"])
def test_first_and_last_month_pass(month):
    assert month_string(month_number(month)) == month


@pytest.mark.parametrize(
    "text",
    [
        *("2026-9", "2026-009", "02026-09", "+2026-09", "2_026-09", "2026-0_9"),
        *(" 2026-09", "2026-09 ", "2026 - 09", "2026-09\n", "\t2026-+9"),
        "\uff12\uff10\uff12\uff16-\uff10\uff19",
    ],
)
def test_other_forms_give_the_same_month_as_before(text):
    assert month_number(text) == month_number("2026-09") == 2026 * 12 + 8


@pytest.mark.parametrize(
    "text",
    ["2026", "2026-00", "2026-13", "2026-09-01", "-2026-09", "2026-", "2026.0-09"],
)
def test_other_text_is_refused_as_before(text):
    with pytest.raises(ValueError):
        month_number(text)


@pytest.mark.parametrize("text", ["2026", "2026-00", "2026-13", "1899-13", "abcd-13"])
def test_the_month_is_checked_before_the_year(text):
    with pytest.raises(ValueError, match=FORMAT):
        month_number(text)


@pytest.mark.parametrize("benefit_month", ["1899-12", "2201-01"])
@pytest.mark.parametrize("entitlement_month", ["2022-02", "2028-01"])
def test_the_benefit_month_is_checked_for_early_and_late_claims(
    entitlement_month, benefit_month
):
    # Born in January 1960: full retirement age is January 2027.
    with pytest.raises(ValueError, match=RANGE):
        claiming_factor(date(1960, 1, 15), entitlement_month, benefit_month)


def test_the_benefit_month_decides_which_credits_count():
    # Full retirement age is June 2016. The 15 months to September 2017 earn 10
    # percent. Until January 2018, only the 7 months of 2016 count.
    birth = date(1950, 6, 15)
    for month in (None, "2017-09", "2017-12"):
        assert claiming_factor(birth, "2017-09", month) == Fraction(157, 150)
    assert claiming_factor(birth, "2017-09", "2018-01") == Fraction(11, 10)


def test_a_month_that_the_calculator_works_out_is_not_checked():
    # A claim at age 70 in January 2200, read in the next January.
    birth = date(2130, 1, 2)
    assert claiming_factor_at(birth, 2200 * 12, 2201 * 12) == Fraction(31, 25)


def test_the_projection_from_a_data_year_does_not_check_its_own_months():
    # Claims at 70 and at 62 in January 2200, read in the next January.
    from policyengine_us.tools.social_security.data_year_projection import (
        data_year_claiming_factor,
    )

    assert data_year_claiming_factor(2192, 840) == Fraction(31, 25)
    assert data_year_claiming_factor(2200, 744) == Fraction(7, 10)


def supplied(entitlement_month):
    return SuppliedRecord(
        source="aime",
        worker_id="a",
        birth_date=date(1950, 6, 15),
        entitlement_month=entitlement_month,
        insured=True,
        eligibility_year=2012,
        aime=3_500,
        no_special_monthly_test=True,
        no_prior_withholding_adjustment=True,
        earnings_test_no_trigger=True,
    )


# The factor times $1,564.80, down to a dime and then to a dollar.
CLAIMS = {"2013-06": 1_251, "2016-06": 1_564, "2017-09": 1_721}


@pytest.mark.parametrize("entitlement_month", CLAIMS)
def test_first_and_last_year_give_thirteen_months(entitlement_month):
    record = supplied(entitlement_month)
    first = calculate_year(record, 1900, bend_points=(767, 4624))
    assert len(first.ledger) == 13
    assert first.ledger[0].entitlement_month == "1899-12"
    assert first.entitlement_total == first.payment_total == 0
    last = calculate_year(record, 2200, bend_points=(767, 4624))
    assert len(last.ledger) == 13
    assert last.ledger[-1].payment_month == "2201-01"
    year = 12 * CLAIMS[entitlement_month]
    assert last.entitlement_total == last.payment_total == year


def test_the_credits_of_the_claim_year_wait_for_january():
    december, january = calculate_year(
        supplied("2017-09"), 2018, bend_points=(767, 4624)
    ).ledger[:2]
    assert december.claiming_factor == Decimal(157) / 150
    assert january.claiming_factor == Decimal("1.1")


@pytest.mark.parametrize("year", [1899, 2201])
@pytest.mark.parametrize("entitlement_month", CLAIMS)
def test_a_requested_year_outside_the_range_is_refused(entitlement_month, year):
    with pytest.raises(ValueError, match=RANGE):
        calculate_year(supplied(entitlement_month), year, bend_points=(767, 4624))


@pytest.mark.parametrize("month", ["1899-12", "2201-01"])
def test_a_settlement_month_outside_the_range_is_refused(month):
    with pytest.raises(ValueError, match=RANGE):
        calculate_year(
            supplied("2013-06"),
            2015,
            bend_points=(767, 4624),
            earnings_test_settlement_months={2014: month},
        )


@pytest.mark.parametrize(
    ("month", "error", "message"),
    [
        ("1899-12", ValueError, RANGE),
        ("2201-01", ValueError, RANGE),
        ("2030-05", LookupError, "read through 2030"),
        # December is still in the year that the events are read through.
        ("2036-12", LookupError, "read through 2036"),
    ],
)
def test_the_valuation_month_is_checked_before_any_parameter_is_read(
    month, error, message, monkeypatch
):
    from policyengine_us.tools.social_security import engine

    def read(parameters, through):
        raise LookupError(f"read through {through}")

    monkeypatch.setattr(engine, "read_parameter_events", read)
    values = dict(
        source="survivor",
        worker_id="a",
        birth_date="1950-06-15",
        entitlement_month="2015-04",
        source_basis="unreformed_eligibility",
        claiming_factor="",
        worker_birth_date="",
        worker_birth_year=1948,
        death_date="",
        death_year=2015,
        basis_provenance="a record",
        ordinary_non_windex=True,
        year_only_not_january_1=True,
        monthly_amount=1_000,
        valuation_month=month,
        composite_ratio="1",
        ratio_description="a ratio",
    )

    def person(name, period):
        return np.array([values.get(name.removeprefix("ss_calculator_"), 0)])

    period = SimpleNamespace(start=SimpleNamespace(year=2026))
    with pytest.raises(error, match=message):
        engine.calculator_output(person, period, None, "annual_payment")


def retirement_basis(monkeypatch, scenario, entitlement_year, others=(), **changes):
    """What population.py makes of one reported retirement benefit in 2030.

    The worker was born in February 1960 and claimed at 65, unless ``changes`` says
    otherwise. Each of ``others`` is one more person, by what sets them apart.
    """
    from policyengine_us.tools.social_security import population

    monkeypatch.setattr(population, "has_input", lambda *_: True)
    prefix = "social_security_retirement_"
    values = {
        prefix + "reported": 12_000,
        prefix + "source": population.SocialSecurityBenefitSource.reported,
        prefix + "entitlement_year": entitlement_year,
        prefix + "entitlement_month": 2,
        prefix + "claim_age_months": 780,
        prefix + "worker_id": "",
        "ss_calculator_birth_date": "",
        "social_security_birth_month": 2,
        "birth_year": 1960,
        "age": 70,
    } | changes

    people = [values, *(values | other for other in others)]

    class Person:
        simulation, ids = None, list(range(len(people)))

        def __call__(self, name, period):
            return np.array([one.get(name, 0) for one in people])

    policy = SimpleNamespace(claiming_scenario=scenario)
    levers = SimpleNamespace(pia_ratio=lambda start: policy)
    ssa = SimpleNamespace(benefit_levers=levers)
    parameters = SimpleNamespace(gov=SimpleNamespace(contrib=SimpleNamespace(ssa=ssa)))
    period = SimpleNamespace(start=SimpleNamespace(year=2030))
    return population._record_basis(Person(), period, parameters, "retirement")


@pytest.mark.parametrize(
    ("birth_year", "claimed_in_2028"), [(1960, Fraction(27, 25)), (0, Fraction(13, 15))]
)
def test_a_supplied_entitlement_year_of_the_population_is_checked(
    birth_year, claimed_in_2028, monkeypatch
):
    # Without a birth year, the claim and the age at the claim, 65, give one.
    def claiming_adjustment(entitlement_year):
        basis = retirement_basis(
            monkeypatch, "entitlement_dates", entitlement_year, birth_year=birth_year
        )
        return basis["claiming_adjustment"][0]

    # 65 in February 2025, 24 months before full retirement age.
    assert claiming_adjustment(2025) == Fraction(13, 15)
    # Born in 1960, the worker claims 12 months after full retirement age.
    assert claiming_adjustment(2028) == claimed_in_2028
    for year in (1899, 2201):
        with pytest.raises(ValueError, match=RANGE):
            claiming_adjustment(year)


SCENARIOS = [
    *("supplied_claim_age", "entitlement_dates", "age_62", "age_65", "fra", "age_70"),
]


@pytest.mark.parametrize("year", [1899, 2201, 2200.5])
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_the_entitlement_year_is_checked_in_every_claiming_scenario(
    scenario, year, monkeypatch
):
    no_birth_month = {"social_security_birth_month": 0}
    for changes in ({}, no_birth_month):
        with pytest.raises(ValueError, match=RANGE):
            retirement_basis(monkeypatch, scenario, year, **changes)


# At 65, full retirement age is 24 months away; at 62, 60 months. At 70, the credits
# of 36 months count.
ADJUSTMENTS = dict(
    zip(SCENARIOS, ["13/15", "13/15", "7/10", "13/15", "1", "31/25"], strict=True)
)


@pytest.mark.parametrize("year", [1900, 2025, 0])
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_only_the_entitlement_year_is_checked_there(scenario, year, monkeypatch):
    # Zero means that the record has no year. A month that the scenario doesn't
    # read can be anything, as before.
    dates = scenario == "entitlement_dates"
    for month in (2,) if dates else (2, 0, 13):
        basis = retirement_basis(
            monkeypatch,
            scenario,
            year,
            social_security_retirement_entitlement_month=month,
        )
        missing = dates and year != 2025
        assert basis["missing_claim_age"].tolist() == [missing]
        assert basis["unmodeled"].tolist() == [missing]
        expected = 0 if missing else Fraction(ADJUSTMENTS[scenario])
        assert basis["claiming_adjustment"] == [expected]
    # A record without a benefit isn't read.
    no_benefit = {"social_security_retirement_reported": 0}
    basis = retirement_basis(monkeypatch, scenario, 1899, **no_benefit)
    assert basis["positive"].tolist() == [False]


def test_the_year_of_somebody_without_a_benefit_is_not_read(monkeypatch):
    prefix = "social_security_retirement_"
    without = {prefix + "reported": 0, prefix + "entitlement_year": 1899}
    basis = retirement_basis(monkeypatch, "entitlement_dates", 2025, [without])
    assert basis["claiming_adjustment"] == [Fraction(13, 15), 1]


def career(first_year, *records, zeros=()):
    records = tuple(EarningsRecord(year, 1_000, 0) for year in records)
    return EarningsHistory(first_year, records, zeros, True)


@pytest.mark.parametrize("year", [1899, 2201])
def test_history_year_outside_the_range_is_refused(year):
    years = range(2000, 2026)
    for history, claim in (
        (career(year), 2026),
        (career(2000, *years), year),
        (career(2000, *years, year), 2026),
        (career(2000, *years, zeros=(year,)), 2026),
    ):
        with pytest.raises(ValueError, match=RANGE):
            history.through_claim(claim)
    with pytest.raises(ValueError, match=RANGE):
        computation_years(year)
    # Each year is checked before the two are compared.
    for eligibility, claim in ((year, 2026), (2022, year)):
        with pytest.raises(ValueError, match=RANGE):
            compute_history(career(2000, *years), eligibility, claim, None)


@pytest.mark.parametrize("year", [True, "2026", 2026.0, None])
def test_a_history_year_still_has_to_be_an_integer(year):
    years = range(2000, 2026)
    message = "History years must be integer calendar years"
    with pytest.raises(ValueError, match=message):
        computation_years(year)
    for eligibility, claim in ((year, 2026), (2022, year)):
        with pytest.raises(ValueError, match=message):
            compute_history(career(2000, *years), eligibility, claim, None)


@pytest.mark.parametrize("year", [1900, 2200])
def test_first_and_last_history_year_pass_this_check(year):
    # 1900 stops at a later check, as before: histories start in 1951.
    history, claim = career(year), 2026
    if year == 2200:
        history, claim = career(2199, 2199), 2200
        assert [row.year for row in history.through_claim(claim)] == [2199]
        return
    with pytest.raises(ValueError, match="within the worker's base years"):
        history.through_claim(claim)


def test_an_ordinary_career_gives_the_same_as_before():
    # $42,000 in each year from 1987 through 2021, with level average wages:
    # 35 years of $42,000 average $3,500 a month.
    years = range(1987, 2022)
    records = tuple(EarningsRecord(year, 42_000, 0) for year in years)
    parameters = HistoryParameters(
        wage_base={year: 100_000 for year in years},
        nawi={year: 50_000 for year in years},
    )
    result = compute_history(
        EarningsHistory(1987, records, (), True), 2022, 2022, parameters
    )
    assert result.aime == 3_500
    assert month_number("2022-02") == 24_265
    # 59 months before full retirement age, which is 67.
    assert claiming_factor(date(1960, 1, 15), "2022-02") == Fraction(169, 240)
