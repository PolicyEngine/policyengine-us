from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    msp_social_security_adjustment,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from importlib import import_module

in_msp_spouse = import_module(
    "policyengine_us.variables.gov.states.in.fssa.msp._in_msp_spouse"
).in_msp_spouse
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    household_has_parent_ids,
)


def _monthly_limit(size, rate, period, parameters, p):
    # The state's chart publishes a fixed increment beyond its last listed size.
    lag = period.start.month < p.fpg_update_month
    maximum = p.largest_listed_group

    def limit_for(n):
        guideline = fpg(n, "CONTIGUOUS_US", period, parameters, lag)
        return np.ceil(np.round(guideline * rate / MONTHS_IN_YEAR, 6))

    limit = limit_for(min_(size, maximum))
    if np.any(size > maximum):
        increment = limit_for(maximum + 1) - limit_for(maximum)
        limit = limit + max_(size - maximum, 0) * increment
    return limit


def in_msp_income_test(person, period, parameters, tier, federal_result):
    p = parameters(period).gov.states["in"].fssa.msp
    limits = parameters(
        period
    ).gov.hhs.medicare.savings_programs.eligibility.income.state_fpl_limit
    rate = limits[tier].IN
    if not rate:
        return federal_result
    year = period.this_year
    spouse = in_msp_spouse(person, period)
    earnings = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion", period),
        0,
    )
    # Section 3455.05.05.10 disregards the January Social Security increase
    # "until April of the same year", a month past the March standard.
    disregards_cola = period.start.month < p.cola_disregard_until_month
    unearned = max_(
        person("ssi_unearned_income", period)
        + msp_social_security_adjustment(person, period, parameters, disregards_cola)
        - min_(
            person("veterans_benefits", period),
            person("medicaid_ltss_va_aid_and_attendance_income", period),
        ),
        0,
    )
    # Section 3470.05.00 disregards court-ordered support paid by the spouse of
    # an applicant/recipient. Section 3455.05.05 gives the disregard for a
    # non-recipient spouse, as 20 CFR 416.1161(a)(10) does for an ineligible
    # spouse. A spouse on Medicare is taken to apply too, so two such spouses
    # share one budget with neither's payments disregarded.
    spouse_applies = msp_spouse_value(person("is_medicare_eligible", year), spouse)
    spouse_support = where(
        spouse_applies,
        0,
        msp_spouse_value(person("child_support_expense", period), spouse),
    )
    spouse_unearned = msp_spouse_value(unearned, spouse)
    spouse_earned = max_(
        msp_spouse_value(earnings, spouse) - max_(spouse_support - spouse_unearned, 0),
        0,
    )
    adult_income = _apply_ssi_exclusions_monthly(
        earnings + spouse_earned,
        unearned + max_(spouse_unearned - spouse_support, 0),
        parameters,
        period,
    )
    pass_income = person("in_msp_pass_income", period)
    adult_income = max_(
        adult_income - pass_income - msp_spouse_value(pass_income, spouse), 0
    )
    base_size = 1 + (spouse >= 0).astype(int)
    # An essential person is a designated caregiver, not any unrelated adult.
    essential_id = person("in_msp_essential_person_id", period)
    has_caregiver = essential_id >= 0
    age = person("monthly_age", period)
    student = person("is_full_time_student", year) | person(
        "is_part_time_college_student", year
    )
    child = (age < p.child_age_limit) | (student & (age < p.student_age_limit))
    if not np.any(child) and not np.any(has_caregiver):
        return adult_income <= _monthly_limit(base_size, rate, period, parameters, p)

    first, second = co_resident_parent_indices(person, year)
    applicant = np.arange(person.count)
    unit = person.tax_unit.reference_entity.members_entity_id
    # With unreported links, use only the tax unit's parent/head and spouse and
    # their child dependents. Explicit links also allow children in other tax units.
    infer_children = ~household_has_parent_ids(person, year) & person(
        "is_tax_unit_head_or_spouse", year
    )
    dependent = person("is_tax_unit_dependent", year)
    person_id = person("person_id", year)
    other_income = _apply_ssi_exclusions_monthly(
        earnings, unearned, parameters, period, general_exclusion=0
    )
    # Compare a child's or essential person's own income with the program
    # standard for the group containing them (IHCPPM 3470.05). Removing a
    # member can lower that standard for the remaining group.
    dependent_incomes = []
    caregiver_count = np.zeros(person.count, dtype=int)
    caregiver_income = np.zeros(person.count)
    for member in household_member_indices(person):
        valid = (member >= 0) & (member != applicant) & (member != spouse)
        i = max_(member, 0)
        linked = (first[i] == applicant) | (second[i] == applicant)
        stepchild = (spouse >= 0) & ((first[i] == spouse) | (second[i] == spouse))
        inferred = infer_children & (unit == unit[i]) & dependent[i]
        is_child = valid & child[i] & (linked | stepchild | inferred)
        if np.any(is_child):
            dependent_incomes.append(where(is_child, other_income[i], np.inf))
        is_caregiver = (
            valid & ~is_child & has_caregiver & (essential_id == person_id[i])
        )
        caregiver_count = caregiver_count + is_caregiver
        caregiver_income = caregiver_income + where(is_caregiver, other_income[i], 0)
    unique_caregiver = caregiver_count == 1
    size = base_size + unique_caregiver.astype(int)
    for member_income in dependent_incomes:
        size = size + np.isfinite(member_income)
    while True:
        limit = _monthly_limit(size, rate, period, parameters, p)
        include_caregiver = unique_caregiver & (caregiver_income < limit)
        eligible_size = base_size + include_caregiver.astype(int)
        for member_income in dependent_incomes:
            eligible_size = eligible_size + (member_income < limit)
        if np.array_equal(size, eligible_size):
            break
        size = eligible_size
    # Children's income is disregarded whenever including it would cause
    # ineligibility. Once group size is established it cannot fail this test.
    income = adult_income + where(include_caregiver, caregiver_income, 0)
    return income <= limit
