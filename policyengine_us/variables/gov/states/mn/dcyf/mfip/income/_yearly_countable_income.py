import numpy as np

from policyengine_us.model_api import (
    MONTHS_IN_YEAR,
    has_input_for_period,
    max_,
    min_,
    where,
)
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._child_support_paid import (
    deduct_child_support_paid,
    deduct_from_payers,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)

# The monthly amounts that lead to the grant. An entry for one of them reaches the
# monthly amounts, but not the ones from yearly sources.
GRANT_STEPS = (
    "mn_mfip_countable_earned_income",
    "mn_mfip_earned_income_after_flat_disregard",
    "tanf_gross_earned_income",
    "mn_mfip_countable_unearned_income",
    "mn_mfip_gross_unearned_income",
)


def yearly_sum(person, sources, period):
    """Each source's stored yearly amount in 64-bit to the nearest cent, added up."""
    total = 0
    for source in sources:
        amount = person(source, period.this_year).astype(np.float64)
        total = total + np.round(amount, 2)
    return total


def twelve_months(population, variable, period):
    """Twelve times a month's amount in 64-bit, to the nearest cent."""
    monthly = population(variable, period).astype(np.float64)
    return np.round(monthly * MONTHS_IN_YEAR, 2)


def parents_farm_profit(person, period):
    """Annual Schedule F profit of a parent or spouse (256P.01, subd. 3)."""
    # Laws 2015, ch. 71, art. 5, sections 31 and 35 enacted 256P.06.
    if (period.start.year, period.start.month) < (2016, 8):
        return np.zeros(person.count)

    year = period.this_year
    child = person("is_child", year)
    outside = child | person("is_grandparent_raising_grandchild", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    # Infer parenthood from filing only if a child lacks parent IDs and
    # no other adult on the return could be that child's parent.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    other_adult = person.tax_unit.any(~child & ~filer)
    parent = ~outside & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > 0)
        | (filer & unlinked_child & ~other_adult)
    )
    member = parent | (~outside & person.marital_unit.any(parent))
    # SSI recipients are outside the assistance unit (142G.17, subd. 3).
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    profit = np.round(person("farm_operations_income", year).astype(np.float64), 2)
    return where(member & ~on_ssi, max_(profit, 0), 0)


def yearly_countable_income(spm_unit, period, parameters):
    """Twelve times mn_mfip_countable_income_for_eligibility, exact to the cent.

    A twelfth of a yearly amount, stored in 32-bit, can land on the wrong side of
    the family wage level. This repeats the same steps on yearly amounts.
    """
    dependent_care = twelve_months(spm_unit, "mn_mfip_dependent_care_deduction", period)
    earned, unearned = yearly_earned_and_unearned(
        spm_unit, period, parameters, dependent_care
    )
    return earned + unearned


def yearly_grant_is_at_least(minimum, spm_unit, period, parameters):
    """Whether the monthly grant is at least the minimum, from the year's cents.

    The same steps as the grant (142G.16, subd. 2) on yearly amounts in 64-bit,
    without the dependent care deduction, which is for the income test only.
    """
    simulation = spm_unit.simulation
    if any(has_input_for_period(simulation, step, period) for step in GRANT_STEPS):
        earned, unearned = (
            np.round(amount.astype(np.float64) * MONTHS_IN_YEAR, 2)
            for amount in deduct_child_support_paid(
                spm_unit,
                period,
                parameters,
                spm_unit("mn_mfip_countable_earned_income", period),
                spm_unit("mn_mfip_countable_unearned_income", period),
            )
        )
    else:
        earned, unearned = yearly_earned_and_unearned(spm_unit, period, parameters, 0)
    limit = twelve_months(spm_unit, "mn_mfip_family_wage_level", period)
    full_ts = twelve_months(spm_unit, "mn_mfip_full_transitional_standard", period)
    grant = min_(max_(limit - earned, 0), full_ts) - unearned
    # Income can end in half a cent, because half of earnings count. Four decimals
    # hold that and leave out what 64-bit subtraction adds.
    return np.round(min_(grant, full_ts), 4) >= minimum * MONTHS_IN_YEAR


def yearly_earned_and_unearned(spm_unit, period, parameters, dependent_care):
    """The year's countable earned and unearned income, exact to the cent."""
    person = spm_unit.members
    p = parameters(period)
    p_mfip = p.gov.states.mn.dcyf.mfip.income
    disregard = p_mfip.earned_income_disregard

    earnings = yearly_sum(person, p.gov.hhs.tanf.cash.income.sources.earned, period)
    earnings = earnings + parents_farm_profit(person, period)
    exempt = person("mn_mfip_has_exempt_student_earnings", period)
    earnings = where(exempt, 0, earnings)
    flat_amount = disregard.flat_amount * MONTHS_IN_YEAR
    after_flat = earnings - min_(max_(earnings, 0), flat_amount)
    earned = max_(
        (max_(spm_unit.sum(after_flat), 0) - dependent_care) * (1 - disregard.rate), 0
    )

    unearned = yearly_sum(person, p_mfip.sources.unearned, period)
    rsdi_exclusion = twelve_months(person, "mn_mfip_rsdi_income_exclusion", period)
    support_exclusion = twelve_months(
        spm_unit, "mn_mfip_child_support_income_exclusion", period
    )
    return deduct_from_payers(
        spm_unit,
        twelve_months(person, "mn_mfip_child_support_expense", period),
        max_(after_flat, 0) * (1 - disregard.rate),
        unearned
        - yearly_sum(person, ["child_support_received"], period)
        - rsdi_exclusion,
        earned,
        spm_unit.sum(unearned - rsdi_exclusion) - support_exclusion,
    )
