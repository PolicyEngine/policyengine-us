"""Average indexed earnings of many workers at once against one at a time.

The reference works out a single worker from 42 U.S.C. 415(b) in exact
fractions. Small stand-ins give the entries and the annual parameters, so no
model is built.
"""

from fractions import Fraction
from types import SimpleNamespace

import numpy as np
import pytest
from policyengine_core.periods import period

import policyengine_us.variables.gov.ssa.social_security.ss_aime as ss_aime_module
from policyengine_us.tools.social_security.earnings import highest_earnings


AGES = (22, 23, 26, 27, 30, 46, 47, 48, 55, 61, 62, 63, 64, 67, 71, 85)
# A year of eligibility for some of them: early, at 62, late or still to come.
YEARS_AFTER_BIRTH = (0, 0, 0, 24, 0, 46, 0, 33, 52, 63, 62, 61, 64, 0, 60, 49)
FIRST_YEAR = 1951
DRAW = "owners_draw_credited_earnings"


class AnnualPerson:
    """Answer each entry for every worker. Amounts are whole cents."""

    def __init__(self, ages, dtype, eligible=0):
        self.ages = np.asarray(ages, dtype=np.int32)
        self.dtype = dtype
        self.eligible = np.zeros(len(ages), dtype=int) + eligible
        social_security = SimpleNamespace(minimum_retirement_age=lambda instant: 62)
        ssa = SimpleNamespace(social_security=social_security)
        parameters = SimpleNamespace(gov=SimpleNamespace(ssa=ssa))
        self.simulation = SimpleNamespace(
            tax_benefit_system=SimpleNamespace(parameters=parameters)
        )

    def __call__(self, name, instant):
        year = instant.start.year
        if name == "age":
            return self.ages
        if name == "birth_year":
            return year - self.ages
        if name == "social_security_worker_computation_year":
            return self.eligible
        if name.startswith("social_security_"):
            return np.zeros(len(self.ages), dtype=int)
        if name == "employment_income":
            cents = 968_733 + (year % 17) * 63_457 + self.ages * 11_703
            cents = cents * np.where((year + self.ages) % 11 == 0, 2, 1)
        elif name == "total_self_employment_income":
            cents = np.where((year + self.ages) % 5 == 0, -345_678, 678_912)
        elif name == DRAW:
            cents = np.where((year + self.ages) % 3 == 0, 2_541_017, 0)
        else:
            raise AssertionError(name)
        return np.asarray(cents / 100, dtype=self.dtype)


def nawi(year):
    return float(f"{2_800 + (year - FIRST_YEAR) * 837.62:.2f}")


def annual_parameters(years_of_earnings=35):
    aime = SimpleNamespace(
        minimum_age_for_earnings=22,
        max_earnings_age=62,
        indexing_age=60,
        years_of_earnings=years_of_earnings,
        months_per_year=12,
    )

    def parameters(instant):
        year = instant.start.year
        assert year >= FIRST_YEAR
        social_security = SimpleNamespace(
            wage_base=20_000 + (year - FIRST_YEAR) * 1_000, aime=aime
        )
        ssa = SimpleNamespace(nawi=nawi(year), social_security=social_security)
        return SimpleNamespace(gov=SimpleNamespace(ssa=ssa))

    return parameters


def lawful_aime(person, position, payment_year, names, usually_left_out=5):
    """42 U.S.C. 415(b) and (f)(2) for one worker."""
    born = payment_year - int(person.ages[position])
    eligible = int(person.eligible[position]) or born + 62
    eligible = min(eligible, payment_year)
    elapsed = len(range(max(born + 22, FIRST_YEAR), eligible))
    left_out = usually_left_out
    if eligible < born + 62:
        left_out = min(left_out, elapsed // 5)
    computation_years = max(elapsed - left_out, 2)
    anchor = max(eligible - 2, FIRST_YEAR)
    indexed = []
    for year in range(FIRST_YEAR, payment_year):
        # 42 U.S.C. 411(b)(2): a loss is no self-employment income.
        cents = sum(
            max(round(100 * float(person(name, period(str(year)))[position])), 0)
            for name in names
        )
        cents = min(cents, 100 * (20_000 + (year - FIRST_YEAR) * 1_000))
        if year < anchor:
            ratio = Fraction(str(nawi(anchor))) / Fraction(str(nawi(year)))
            cents = (cents * ratio + Fraction(1, 2)) // 1
        indexed.append(cents)
    highest = sorted(indexed, reverse=True)[:computation_years]
    return sum(highest) // (100 * 12 * computation_years)


@pytest.fixture(autouse=True)
def entries_since_1951(monkeypatch):
    monkeypatch.setattr(
        ss_aime_module, "earliest_input_year", lambda simulation: FIRST_YEAR
    )


def compute(person, payment_year, additional=None, **policy):
    return ss_aime_module._compute_aime(
        person, period(str(payment_year)), annual_parameters(**policy), additional
    )


@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.int32, np.int64])
@pytest.mark.parametrize("payment_year", [1990, 2026, 2039, 2200])
@pytest.mark.parametrize("additional", [None, DRAW])
@pytest.mark.parametrize("entered", [False, True])
def test_every_worker_gets_the_statutory_average(
    dtype, payment_year, additional, entered
):
    eligible = 0
    if entered:
        after = np.array(YEARS_AFTER_BIRTH)
        eligible = np.where(after > 0, payment_year - np.array(AGES) + after, 0)
    person = AnnualPerson(AGES, dtype, eligible)
    names = ["employment_income", "total_self_employment_income"]
    names += [additional] if additional else []
    expected = [lawful_aime(person, i, payment_year, names) for i in range(len(AGES))]
    actual = compute(person, payment_year, additional)
    np.testing.assert_array_equal(actual, expected)
    # Nobody's result depends on who else is in the calculation.
    for i, age in enumerate(AGES):
        alone = AnnualPerson([age], dtype, person.eligible[i])
        assert compute(alone, payment_year, additional)[0] == actual[i]


@pytest.mark.parametrize(
    "payment_year, last", [(2026, 2025), (2200, 2199), (2201, 2199)]
)
def test_earnings_end_before_the_calculators_last_year(payment_year, last):
    person, asked = AnnualPerson(AGES, np.float64), []

    def recorder(name, instant):
        if name == "employment_income":
            asked.append(instant.start.year)
        return person(name, instant)

    recorder.simulation = person.simulation
    compute(recorder, payment_year)
    assert asked == list(range(FIRST_YEAR, last + 1))


@pytest.mark.parametrize("years_of_earnings", [30, 35, 38, 40])
def test_a_reform_of_the_35_years_moves_the_years_left_out(years_of_earnings):
    person = AnnualPerson(AGES, np.float64)
    names = ["employment_income", "total_self_employment_income"]
    expected = [
        lawful_aime(person, i, 2026, names, usually_left_out=40 - years_of_earnings)
        for i in range(len(AGES))
    ]
    actual = compute(person, 2026, years_of_earnings=years_of_earnings)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.int32, np.int64])
def test_short_career_padding_retains_legacy_float64_promotion(dtype):
    amounts = np.arange(14, dtype=dtype).reshape(2, 7)
    expected = np.hstack([np.sort(amounts, axis=1)[:, ::-1], np.zeros((2, 28))])
    actual = highest_earnings(amounts, 35)
    assert actual.dtype == expected.dtype == np.dtype("float64")
    np.testing.assert_array_equal(actual, expected)
