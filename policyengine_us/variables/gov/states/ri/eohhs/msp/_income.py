from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    msp_annual_amount,
)
from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)
from policyengine_us.variables.gov.states.ri.eohhs.msp._household import (
    ri_msp_separate_budget,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_family_income import (
    msp_total_for_children,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_countable_amounts,
    msp_spouse_value,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ri_msp_deemed_income(person, period, parameters, spouse, own_income, dependent):
    # § 1.11.5(C) allows an ineligible child's living allowance and child
    # support paid for a child outside the home before testing the spouse's
    # *net* income against the difference in the SSI benefit rates.
    earned = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion", period),
        0,
    )
    unearned = max_(person("ssi_unearned_income", period), 0)
    spouse_earned = msp_spouse_value(earned, spouse)
    spouse_unearned = msp_spouse_value(unearned, spouse)
    allocations = msp_total_for_children(
        person,
        period,
        spouse,
        dependent * person("ssi_ineligible_child_allocation_monthly", period),
    )
    support = msp_spouse_value(person("child_support_expense", period), spouse)
    deductions = allocations + support
    spouse_earned = max_(spouse_earned - max_(deductions - spouse_unearned, 0), 0)
    spouse_unearned = max_(spouse_unearned - deductions, 0)
    net_spouse = _apply_ssi_exclusions_monthly(
        spouse_earned, spouse_unearned, parameters, period
    )
    combined = _apply_ssi_exclusions_monthly(
        earned + spouse_earned, unearned + spouse_unearned, parameters, period
    )
    ssi = parameters(period).gov.ssa.ssi.amount
    return where(net_spouse > ssi.couple - ssi.individual, combined, own_income)


def ri_msp_parents(person, period, child):
    # Use named co-resident parents. Only in the absence of links,
    # approximate parentage with a related dependent's resident filers.
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    infer = (
        ~has_parent_ids(person, year)
        & person("is_tax_unit_dependent", year)
        & person("is_related_to_head_or_spouse", year)
    )
    home = person.household.reference_entity.members_entity_id
    rows = np.arange(person.count)

    def parent(link, role):
        candidate = (
            person.tax_unit.sum(where(person(role, year), rows + 1, 0)).astype(int) - 1
        )
        resident = (candidate >= 0) & (home[np.maximum(candidate, 0)] == home)
        return where(infer & resident & (candidate != rows), candidate, link)

    first = parent(first, "is_tax_unit_head")
    second = parent(second, "is_tax_unit_spouse")
    applicant = (
        child
        & person("ri_msp_is_applicant", period)
        & ~person("ri_msp_seeks_katie_beckett", period)
        & ((first >= 0) | (second >= 0))
    )

    def parents(values):
        return msp_spouse_value(values, first) + msp_spouse_value(values, second)

    def children(values):
        total = np.zeros(person.count)
        for member in household_member_indices(person):
            i = np.maximum(member, 0)
            shared = ((first >= 0) & ((first == first[i]) | (first == second[i]))) | (
                (second >= 0) & ((second == first[i]) | (second == second[i]))
            )
            total = total + where((member >= 0) & shared, values[i], 0)
        return total

    both = (first >= 0) & (second >= 0)
    count = max_(1, children(applicant))
    return applicant, parents, children, both, count


def ri_msp_child_income(person, period, parameters, dependent, income):
    # Section 1.11.5(D)(2). The allowance multiplies the deeming standard by
    # the number of nonapplicant children and deducts each child's income from
    # that sum. Deduct the remainder before the parents' exclusions, then split
    # the excess equally.
    p = parameters(period).gov.states.ri.eohhs.msp
    child = (person("monthly_age", period) < p.parental_income_age_limit) & ~person(
        "ri_msp_exempt_from_parental_income", period
    )
    if not np.any(child & person("ri_msp_is_applicant", period)):
        return income
    applicant, parents, children, both, count = ri_msp_parents(person, period, child)
    if not applicant.any():
        return income
    ssi = parameters(period).gov.ssa.ssi
    earned = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion", period),
        0,
    )
    unearned = max_(person("ssi_unearned_income", period), 0)
    nonapplicant = (
        dependent
        & ~person("ri_msp_is_applicant", period)
        & ~person.spm_unit("is_tanf_enrolled", period)
    )
    standard = ssi.amount.couple - ssi.amount.individual
    allocation = max_(children(where(nonapplicant, standard - earned - unearned, 0)), 0)
    net = _apply_ssi_exclusions_monthly(
        parents(earned),
        parents(unearned),
        parameters,
        period,
        general_exclusion=ssi.income.exclusions.general + allocation,
    )
    allowance = where(both, ssi.amount.couple, ssi.amount.individual)
    deemed = max_(net - allowance, 0) / count
    counted = _apply_ssi_exclusions_monthly(
        earned, unearned + deemed, parameters, period
    )
    return where(applicant & (deemed > 0), counted, income)


def ri_msp_income_test(person, period, parameters, tier, federal_result):
    msp = parameters(period).gov.states.ri.eohhs.msp
    limits = parameters(
        period
    ).gov.hhs.medicare.savings_programs.eligibility.income.state_fpl_limit
    rate = limits[tier].RI
    if not rate:
        return federal_result
    # § 1.11.2(A)(2)(c) excludes children receiving SSI from the group.
    child = (
        (person("monthly_age", period) < msp.child_age_limit)
        & ~receives_ssi_for_period(
            person, period, branch_name=person.simulation.branch_name
        )
        & (person("ssi", period) == 0)
    )
    income = person("msp_countable_income", period)
    spouse = _ssi_spouse_index(person, period.this_year)
    separate = ri_msp_separate_budget(person, period, spouse)
    spouse = where(separate, -1, spouse)
    joint = msp_spouse_value(person("ri_msp_is_applicant", period), spouse)
    nonapplying_spouse = (spouse >= 0) & ~joint
    undeemed_income = income
    personal_budget = separate | nonapplying_spouse
    if np.any(personal_budget) and not has_input_for_period(
        person.simulation, "msp_countable_income", period
    ):
        personal, _, _ = msp_countable_amounts(person, period, parameters, spouse)
        undeemed_income = where(personal_budget, personal / MONTHS_IN_YEAR, income)
        income = where(separate, undeemed_income, income)
        if tier == "qi":
            deemed = ri_msp_deemed_income(
                person, period, parameters, spouse, undeemed_income, child
            )
            income = where(nonapplying_spouse, deemed, income)
    # QMB and SLMB count a joint applicant couple, but do not deem a
    # nonapplying spouse's income. QI also counts deemed income.
    size = 1 + (spouse >= 0) + msp_total_for_children(person, period, spouse, child)
    guideline = fpg(size, "CONTIGUOUS_US", period, parameters)
    # QMB, and SLMB once it is subsumed into QMB, include the rounded-up
    # ceiling. § 1.7.2(A)(2)-(3) requires SLMB before then and QI income
    # less than the percentage.
    if tier == "qmb":
        return undeemed_income <= np.ceil(guideline * rate / MONTHS_IN_YEAR)
    slmb = np.round(guideline * limits.slmb.RI, 2)
    if limits.slmb.RI == limits.qmb.RI:
        meets_slmb = undeemed_income <= np.ceil(slmb / MONTHS_IN_YEAR)
    else:
        meets_slmb = msp_annual_amount(undeemed_income) < slmb
    if tier == "slmb":
        return meets_slmb
    if not has_input_for_period(person.simulation, "msp_countable_income", period):
        income = ri_msp_child_income(person, period, parameters, child, income)
    return meets_slmb | (msp_annual_amount(income) < np.round(guideline * rate, 2))
