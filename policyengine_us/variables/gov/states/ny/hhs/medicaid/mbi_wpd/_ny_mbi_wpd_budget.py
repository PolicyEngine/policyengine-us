from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def basic_disability(person, period):
    # A worker can meet the disability standard above substantial gainful activity.
    return (
        person("meets_ssi_disability_criteria", period.this_year)
        | person("is_blind", period.this_year)
        | (person("social_security_disability", period) > 0)
    )


def ssi_related(person, period):
    return (
        basic_disability(person, period)
        | person("ny_mbi_wpd_medically_improved", period)
        | person("is_ssi_aged", period.this_year)
    )


def monthly_limit(person, period, parameters, size, rate):
    group = person.household("state_group_str", period)
    annual = fpg(size, group, period, parameters) * rate
    return np.ceil(np.round(annual / MONTHS_IN_YEAR, 2))


def net_income(earned, unearned, exclusions, impairment=0, blind=0):
    # MRG B-3 and B-4. New York rounds the half *deduction* up to the
    # next dollar, including in the parents' budget under C-2.
    general_left = max_(exclusions.general - unearned, 0)
    after_general = max_(unearned - exclusions.general, 0)
    balance = max_(earned - general_left - exclusions.earned - impairment, 0)
    deduction = np.ceil(balance * exclusions.earned_share)
    return after_general + max_(balance - deduction - blind, 0)


def allocate(earned, unearned, allowance):
    # Satisfy child allocations out of unearned income first.
    earned = max_(earned - max_(allowance - unearned, 0), 0)
    return earned, max_(unearned - allowance, 0)


def child_allocations(person, period):
    # Count children of either spouse. For a child without parent links
    # use the parents' tax units, including spouses who file separately.
    amount = person("ny_mbi_wpd_child_allocation", period)
    if not amount.any():
        return 0
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    member = np.arange(person.count)
    first, second = co_resident_parent_indices(person, year)
    linked = has_parent_ids(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spouse_unit = where(spouse >= 0, tax_unit[np.maximum(spouse, 0)], -1)
    total = np.zeros(person.count)
    for child in household_member_indices(person):
        index = np.maximum(child, 0)
        named = (first[index] == member) | (second[index] == member)
        partner = (spouse >= 0) & ((first[index] == spouse) | (second[index] == spouse))
        same_unit = (tax_unit[index] == tax_unit) | (tax_unit[index] == spouse_unit)
        counts = (child >= 0) & where(linked[index], named | partner, same_unit)
        total = total + where(counts, amount[index], 0)
    return total


def default_earnings(person, period):
    return add(
        person,
        period,
        [
            "ssi_earned_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        ],
    )


def earnings(person, period):
    amount = person("ny_mbi_wpd_earned_income", period)
    entered = person("ny_mbi_wpd_earned_income_entered", period)
    if not entered.any():
        return amount
    return where(entered, amount, default_earnings(person, period))


def default_gross_pay(person, period):
    wages = max_(person("employment_income", period), 0)
    pretax = max_(person("pre_tax_health_insurance_premiums", period), 0)
    return max_(earnings(person, period) + min_(wages, pretax), wages)


def _limited_share(amount, prior, cap, joint, index):
    """Share one limit across a couple without counting either amount twice."""
    total = amount + where(joint, amount[index], 0)
    allowed = min_(total, max_(cap - prior, 0))
    return amount * np.divide(
        allowed, total, out=np.zeros_like(total, dtype=float), where=total > 0
    )


def budget_income(person, period, parameters):
    """Deduct irregular income and student earnings before the ordinary disregards."""
    p = parameters(period).gov.ssa.ssi.income.exclusions
    spouse = _ssi_spouse_index(person, period.this_year)
    index = np.maximum(spouse, 0)
    couple = (spouse >= 0) & ~person("receives_ssi", period)[index]
    related = ssi_related(person, period)
    joint = couple & related & related[index]

    def irregular(month, source, cap):
        amount = max_(person(source, month), 0)
        if not amount.any():
            return 0
        prior = np.zeros(person.count)
        for offset in range(1, (month.start.month - 1) % 3 + 1):
            used = max_(person(source, month.offset(-offset)), 0)
            prior = prior + used + where(couple, used[index], 0)
        return _limited_share(amount, prior, cap, couple, index)

    def wages(month):
        adjusted = earnings(person, month) - person(
            "self_employment_tax_ald_person", month
        )
        one_time = irregular(
            month,
            "medicaid_ltss_infrequent_or_irregular_earned_income",
            p.infrequent_or_irregular.earned_quarterly_cap,
        )
        return max_(adjusted - one_time, 0)

    student = p.blind_or_disabled_working_student

    def attends(month):
        regular = person("medicaid_ltss_is_ssi_regularly_attending_student", month)
        explicit = person(
            "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker", month
        )
        enrolled = regular | (
            ~explicit & person("is_full_time_student", month.this_year)
        )
        return enrolled & (person("age_in_month", month) < student.age_limit)

    earned = wages(period)
    attending = attends(period)
    if attending.any():
        # SI 00820.510 E. A student deemor has a separate limit. Two
        # SSI-related workers share the monthly and calendar-year limits.
        prior = np.zeros(person.count)
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month - 1]:
            eligible = attends(month)
            if eligible.any():
                amounts = where(eligible, wages(month), 0)
                prior = prior + min_(
                    amounts + where(joint, amounts[index], 0), student.amount
                )
        cap = min_(student.amount, max_(student.cap - prior, 0))
        earned = earned - _limited_share(
            where(attending, earned, 0), 0, cap, joint, index
        )
    irregular_unearned = irregular(
        period,
        "medicaid_ltss_infrequent_or_irregular_unearned_income",
        p.infrequent_or_irregular.unearned_quarterly_cap,
    )
    return earned, max_(person("ssi_unearned_income", period) - irregular_unearned, 0)


def work_expenses(person, period):
    blind = person("is_blind", period.this_year)
    impairment = where(
        blind,
        0,
        max_(person("medicaid_ltss_impairment_related_work_expenses", period), 0),
    )
    blind_cost = where(
        blind, max_(person("medicaid_ltss_blind_work_expenses", period), 0), 0
    )
    return impairment, blind_cost


def spouse_income(person, period, earned, unearned):
    # MRG B-1 and B-2. Do not use SSI's FBR difference for the NY test.
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    index = np.maximum(spouse, 0)
    available = (spouse >= 0) & ~person("receives_ssi", period)[index]
    related = ssi_related(person, period)[index]
    threshold = person("ny_mbi_wpd_allocation_standard", period)
    allowance = where(
        related,
        0,
        child_allocations(person, period)
        + max_(person("child_support_expense", period)[index], 0),
    )
    earned, unearned = allocate(
        earned[index],
        unearned[index],
        allowance,
    )
    couple = available & (related | (earned + unearned >= threshold))
    return couple, index, where(couple, earned, 0), where(couple, unearned, 0)
