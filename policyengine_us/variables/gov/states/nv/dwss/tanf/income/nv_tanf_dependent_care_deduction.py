import numpy as np
from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class nv_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF unreimbursed dependent care deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=25",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=26",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=26",
    )

    def formula_2020_12_31(spm_unit, period, parameters):
        nv = parameters(period).gov.states.nv
        person = spm_unit.members
        age = person("age_in_month", period)
        disabled = person("is_disabled", period.this_year)
        dependent_child = person("nv_tanf_is_dependent_child", period)
        eligible_child = dependent_child & (
            (age < nv.dwss.tanf.income.childcare_age_limit) | disabled
        )
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        eligible_adult = (
            (age >= adult_age)
            & disabled
            & person("nv_tanf_is_assistance_unit_member", period)
        )

        reported = person("nv_tanf_qualified_dependent_care_expenses", period)
        childcare = max_(person("pre_subsidy_childcare_expenses", period), 0)
        out_of_pocket = childcare
        if childcare.any():
            out_of_pocket = nv_tanf_childcare_after_reimbursement(
                spm_unit, period, childcare, reported
            )
        adult_care = max_(person("care_expenses", period), 0)
        # A-300 excludes reported SSI recipients even for a qualified bill.
        child_in_grant = eligible_child
        if period.start >= instant("2024-11-01"):
            child_in_grant = eligible_child & ~person("receives_ssi", period)

        # A-660.2 requires care for employment. A reported amount (including
        # zero) already specifies how much care was necessary.
        needs_care = child_in_grant
        if period.start >= instant("2025-08-01"):
            needs_care = child_in_grant & ~nv_tanf_second_parent_can_care(
                spm_unit, period, child_in_grant, adult_age
            )
        estimated = needs_care * out_of_pocket + eligible_adult * adult_care
        deduction = spm_unit.sum(
            where(
                reported >= 0, reported * (child_in_grant | eligible_adult), estimated
            )
        )

        # A reported unit total can be used when child costs are unattributed
        # and the unit has no age- or membership-ineligible minor.
        if nv_tanf_has_input(spm_unit, "childcare_expenses", period.this_year):
            minor = age < adult_age
            use_unit_total = (
                spm_unit.any(needs_care)
                & ~spm_unit.any(minor & ~eligible_child)
                & ~spm_unit.any((childcare > 0) | (reported >= 0))
            )
            deduction += use_unit_total * max_(
                spm_unit("childcare_expenses", period), 0
            )
        return deduction


def nv_tanf_childcare_after_reimbursement(spm_unit, period, childcare, reported):
    year = period.this_year
    # A positive net cost shows how much of that bill was reimbursed. Zero can
    # also mean care that doesn't qualify, so it shows nothing.
    settled = reported > 0
    if nv_tanf_has_input(spm_unit, "child_care_subsidies", year):
        reimbursement = spm_unit("child_care_subsidies", period)
    elif nv_tanf_has_input(spm_unit, "nv_child_care_subsidies", year):
        reimbursement = spm_unit("nv_child_care_subsidies", period)
    else:
        # The estimate covers CCDP-eligible children only, so a net cost
        # frees none of it for the other bills.
        reimbursement = spm_unit("nv_ccdp", period)
        settled = np.zeros_like(settled)
    shown = spm_unit.sum(settled * max_(childcare - reported, 0))
    reimbursement = max_(reimbursement - shown, 0)
    childcare = where(settled, 0, childcare)

    # Pay CCDP-eligible bills first. Split each group's reimbursement
    # proportionally, including when all bills fall in the second group.
    covered = spm_unit.members("nv_ccdp_eligible_child", period)
    first = spm_unit.sum(childcare * covered)
    other = spm_unit.sum(childcare * ~covered)
    cost = where(covered, spm_unit.project(first), spm_unit.project(other))
    payment = spm_unit.project(reimbursement) - where(
        covered, 0, spm_unit.project(first)
    )
    share = childcare / where(cost > 0, cost, 1)
    return max_(childcare - max_(payment, 0) * share, 0)


def nv_tanf_second_parent_can_care(spm_unit, period, child, adult_age):
    """Identify children with two resident parents and one available to care.

    Earnings, hours, study, disability and other reported CCDF activities
    preserve the deduction when neither parent is available.
    """
    person = spm_unit.members
    year = period.this_year
    adult = person("age_in_month", period) >= adult_age
    works = (
        (person("employment_income_before_lsr", year) > 0)
        | (person("self_employment_income_before_lsr", year) != 0)
        | (person("sstb_self_employment_income_before_lsr", year) != 0)
        | (person("tanf_gross_earned_income", period) != 0)
        | (person("weekly_hours_worked_before_lsr", year) > 0)
    )
    studies = (
        person("is_full_time_student", year)
        | person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("is_in_secondary_school", year)
    )
    unable = (
        person("is_disabled", year)
        | person("is_permanently_and_totally_disabled", year)
        | person("is_incapable_of_self_care", year)
        | person("is_blind", year)
        | person("receives_ssi", period)
        | (person("social_security_disability", year) > 0)
    )
    free = adult & ~works & ~studies & ~unable

    unit = spm_unit.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    both = (first >= 0) & (second >= 0)
    both = both & (unit[first] == unit) & (unit[second] == unit)
    by_id = both & (free[first] | free[second])

    # With no links, infer parents only on a return without a third adult.
    tax = person.tax_unit
    couple = person("is_tax_unit_head_or_spouse", year)
    no_ids = (person("parent_1_id", year) == 0) & (person("parent_2_id", year) == 0)
    by_return = (
        no_ids
        & ~couple
        & (tax.sum(couple) == 2)
        & (tax.max(where(couple, unit, -np.inf)) == unit)
        & (tax.min(where(couple, unit, np.inf)) == unit)
        & ~tax.any(adult & ~couple)
        & tax.any(couple & free)
    )
    other_reason = spm_unit.project(spm_unit("meets_ccdf_activity_test", year))
    return child & (by_id | by_return) & ~other_reason


def nv_tanf_has_input(entity, name, period):
    simulation = entity.simulation
    holder = simulation.get_holder(name)
    return period in holder.get_input_periods(simulation.branch_name)
