from policyengine_us.model_api import *
import numpy as np
from policyengine_us.tools.general import earliest_input_year
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.social_security.always_on import (
    counted_birth_years,
    worker_eligibility_years,
)
from policyengine_us.tools.social_security.earnings import (
    highest_earnings,
    index_covered_earnings,
)
from policyengine_us.tools.social_security.history import LAST_YEAR

# 42 U.S.C. 415(b)(2)(B) counts no year before 1951.
FIRST_BASE_YEAR = 1951


class ss_aime(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    defined_for = "ss_aime_eligible"
    label = "Average Indexed Monthly Earnings (AIME)"
    documentation = (
        "Average Indexed Monthly Earnings for Social Security "
        "benefit calculation. Uses ss_aime_input when provided, "
        "otherwise computes whole dollars from the earnings entered for "
        "earlier years. Earnings of a year count from the "
        "next January on. The year of eligibility is the one that ss_pia "
        "uses. Somebody eligible before 62 counts as a disabled worker."
    )
    unit = USD
    reference = (
        "https://www.ssa.gov/OACT/COLA/Benefits.html#aime",
        "https://uscode.house.gov/us/usc/t42/s411/#b",
        "https://uscode.house.gov/us/usc/t42/s415/#b",
        "https://www.ecfr.gov/current/title-20/section-404.211",
    )

    def formula(person, period, parameters):
        # Check for direct AIME input override
        aime_input = person("ss_aime_input", period)
        has_input = aime_input > 0

        # Compute AIME from earnings history
        computed_aime = _aime_from_records(person, period, parameters)

        return where(has_input, aime_input, computed_aime)


def _aime_from_records(person, period, parameters, *, history=None):
    simulation = person.simulation
    holder = simulation.get_holder("ss_covered_earnings_this_year")
    return _compute_aime(
        person,
        period,
        parameters,
        history=history,
        covered_periods=holder.get_input_periods(simulation.branch_name),
    )


def _compute_aime(
    person,
    period,
    parameters,
    additional_earnings_variable=None,
    *,
    history=None,
    covered_periods=(),
):
    year = period.start.year
    p = parameters(period).gov.ssa.social_security.aime
    birth_year = counted_birth_years(person, period)
    tree = person.simulation.tax_benefit_system.parameters
    eligible = worker_eligibility_years(person, period, tree)

    # 42 U.S.C. 415(b)(2): the years after the one of turning 21 and before the
    # one of eligibility, less five. A disabled worker leaves out one fifth of
    # them, at most five. The parameters describe a worker eligible at 62.
    first_year = max_(birth_year + p.minimum_age_for_earnings, FIRST_BASE_YEAR)
    elapsed = max_(eligible - first_year, 0)
    left_out = p.max_earnings_age - p.minimum_age_for_earnings - p.years_of_earnings
    disabled = eligible < birth_year + p.max_earnings_age
    left_out = where(disabled, min_(elapsed // 5, left_out), left_out)
    computation_years = max_(elapsed - left_out, 2)

    # 415(b)(3): earlier wages are indexed to the second year before eligibility.
    indexing_year = eligible - (p.max_earnings_age - p.indexing_age)
    indexing_year = max_(indexing_year, FIRST_BASE_YEAR)
    indexing_nawi = np.ones(len(eligible))
    for each in np.unique(indexing_year):
        each_period = period.this_year.offset(int(each) - year)
        indexing_nawi[indexing_year == each] = parameters(each_period).gov.ssa.nawi

    # 415(f)(2): a year's earnings count from the next January on, so those of
    # the year asked for stay out. Before the first entry there are none, and
    # none count from the calculator's last year on.
    first_entry = earliest_input_year(person.simulation) or year
    months = computation_years * p.months_per_year
    indexed_cents = [np.zeros(len(eligible), dtype=np.int64)]
    for earnings_year in range(max(first_entry, FIRST_BASE_YEAR), min(year, LAST_YEAR)):
        if history is not None and earnings_year in history:
            history[earnings_year] = _monthly_average(
                indexed_cents, months, computation_years
            )
        year_period = period.this_year.offset(earnings_year - year)
        employment_income = person("employment_income", year_period).astype(float)
        # 42 U.S.C. 411(b)(2): a loss is no self-employment income, so it takes
        # nothing off the wages.
        self_employment_income = max_(
            person("total_self_employment_income", year_period), 0
        )
        total_earnings = employment_income + self_employment_income
        if additional_earnings_variable is not None:
            total_earnings = total_earnings + person(
                additional_earnings_variable, year_period
            )
        gov = parameters(year_period).gov.ssa
        if year_period in covered_periods:
            # A zero can mean noncovered wages or a blank in another worker's
            # record. Only that worker's own entry replaces the year's wages.
            name = "ss_covered_earnings_this_year"
            total_earnings = where(
                reported(person, name, year_period),
                person(name, year_period),
                total_earnings,
            )
        covered = min_(total_earnings, gov.social_security.wage_base)
        # Whole cents, because entries may be stored in single precision.
        cents = np.round(covered * 100)
        indexed = index_covered_earnings(cents, gov.nawi, indexing_nawi)
        counted = where(earnings_year < indexing_year, indexed, cents)
        indexed_cents.append(np.floor(counted + 0.5).astype(np.int64))

    return _monthly_average(indexed_cents, months, computation_years)


def _monthly_average(indexed_cents, months, computation_years):
    ranked = highest_earnings(np.column_stack(indexed_cents), len(indexed_cents))
    counts = np.arange(len(indexed_cents)) < computation_years[:, None]
    # 415(b)(1) and (e): the months of those years, cut to the dollar.
    return np.sum(ranked * counts, axis=1) // (months * 100)
