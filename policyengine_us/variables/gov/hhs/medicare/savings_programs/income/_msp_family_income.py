from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
    msp_unearned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def msp_parent_rows(person, period):
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    # When parent links are missing, use the co-resident tax head and spouse
    # of a related dependent. A named absent parent never triggers inference.
    infer = (
        ~has_parent_ids(person, year)
        & person("is_tax_unit_dependent", year)
        & person("is_related_to_head_or_spouse", year)
    )
    rows = np.arange(person.count)
    home = person.household.reference_entity.members_entity_id

    step_id = person("msp_stepparent_id", period)
    person_id = person("person_id", year)

    def parent(link, role):
        candidate = (
            person.tax_unit.sum(where(person(role, year), rows + 1, 0)).astype(int) - 1
        )
        resident = (candidate >= 0) & (home[np.maximum(candidate, 0)] == home)
        parent_row = where(infer & resident & (candidate != rows), candidate, link)
        is_step = (step_id >= 0) & (person_id[np.maximum(parent_row, 0)] == step_id)
        return where(is_step, -1, parent_row)

    return parent(first, "is_tax_unit_head"), parent(second, "is_tax_unit_spouse")


def msp_total_for_children(person, period, spouse, per_child):
    # Sum the supplied amount once for each child of either adult. When a situation supplies
    # no parent links for a child, use tax dependents of the two adults.
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    linked = has_parent_ids(person, year)
    own = np.arange(person.count)
    head = person("is_tax_unit_head_or_spouse", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spouse_unit = where(spouse >= 0, tax_unit[np.maximum(spouse, 0)], -1)
    dependent = person("is_tax_unit_dependent", year)
    total = np.zeros(person.count)
    for member in household_member_indices(person):
        child = np.maximum(member, 0)
        named = (first[child] == own) | (second[child] == own)
        spouses_child = (spouse >= 0) & (
            (first[child] == spouse) | (second[child] == spouse)
        )
        tax_child = dependent[child] & (
            (head & (tax_unit[child] == tax_unit)) | (tax_unit[child] == spouse_unit)
        )
        eligible_child = (member >= 0) & (member != own) & (member != spouse)
        total = total + where(
            eligible_child & where(linked[child], named | spouses_child, tax_child),
            per_child[child],
            0,
        )
    return total


def msp_family_income(
    person,
    period,
    parameters,
    spouse,
    child_allocation,
    spouse_exclusion=0,
    court_ordered_support=0,
    deemed_unearned=0,
):
    # Both Maine and Vermont first use these exclusions against unearned
    # income, then against earnings before applying the SSI earned exclusion.
    earned = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion", period),
        0,
    )
    unearned = max_(msp_unearned_income(person, period, parameters) / MONTHS_IN_YEAR, 0)
    spouse_unearned = msp_spouse_value(unearned, spouse)
    spouse_earned = msp_spouse_value(earned, spouse)
    combined_earned = earned + max_(
        spouse_earned - max_(spouse_exclusion - spouse_unearned, 0), 0
    )
    combined_unearned = (
        unearned + deemed_unearned + max_(spouse_unearned - spouse_exclusion, 0)
    )
    allocation = msp_total_for_children(person, period, spouse, child_allocation)
    general = parameters(period).gov.ssa.ssi.income.exclusions.general
    irwe = person("medicaid_ltss_impairment_related_work_expenses", period)
    bwe = person("medicaid_ltss_blind_work_expenses", period)
    return _apply_ssi_exclusions_monthly(
        combined_earned,
        combined_unearned,
        parameters,
        period,
        general_exclusion=general + allocation + court_ordered_support,
        impairment_work_expense=irwe + msp_spouse_value(irwe, spouse),
        blind_work_expense=bwe + msp_spouse_value(bwe, spouse),
    )
