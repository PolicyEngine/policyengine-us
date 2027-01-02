import numpy as np
from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported as has_entry
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    nv_ccdp_child_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class nv_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF unreimbursed dependent care deduction"
    documentation = (
        "Report necessary care net of reimbursement for each child, including "
        "zero. Otherwise, general aid is split by bill when coverage differs "
        "and no net costs are supplied. Nevada aid cannot explain a lower "
        "net cost for an uncovered child. From August 2025, a second parent "
        "must report zero hours or no work program to be treated as available. "
        "Report training or the necessary cost if that parent cannot give care."
    )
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
        # An itemized charge, even zero, suppresses the default split of
        # pooled bills in other homes. Restore it only where charges are absent.
        year = period.this_year
        if nv_tanf_has_input(person, "pre_subsidy_childcare_expenses", year):
            itemized = has_entry(person, "pre_subsidy_childcare_expenses", year)
            pooled = ~spm_unit.any(itemized)
            if pooled.any():
                shares = person("shares_childcare_bill", year)
                bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
                share = max_(bill, 0) / max_(spm_unit.sum(shares), 1)
                childcare = where(
                    spm_unit.project(pooled) & shares,
                    spm_unit.project(share),
                    childcare,
                )
        out_of_pocket = childcare
        if childcare.any():
            out_of_pocket = nv_tanf_childcare_after_reimbursement(
                spm_unit, period, parameters, childcare, reported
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


def nv_tanf_childcare_after_reimbursement(
    spm_unit, period, parameters, childcare, reported
):
    year = period.this_year
    general = has_entry(spm_unit, "child_care_subsidies", year)
    nevada = has_entry(spm_unit, "nv_child_care_subsidies", year)
    entered = general | nevada
    person = spm_unit.members
    estimated = childcare
    if not entered.all():
        # CCDP pays only the children covered this month. Keep each child's
        # share on that bill even if a reported net cost replaces the estimate.
        covered = person("nv_ccdp_eligible_child", period)
        if period.start >= instant("2024-07-01"):
            covered = person("nv_ccdp_qualified_child", period)
        bills = childcare * covered
        total = spm_unit.sum(bills)
        payment = min_(max_(spm_unit("nv_ccdp", period), 0), total)
        share = bills / spm_unit.project(where(total > 0, total, 1))
        estimated = max_(childcare - spm_unit.project(payment) * share, 0)
        if not entered.any():
            return estimated

    # A lower net cost outside CCDP coverage cannot use up Nevada aid.
    # A reported zero can also mean none of the care was necessary.
    covered = person("nv_ccdp_eligible_child", period)
    if period.start >= instant("2024-07-01"):
        covered = nv_ccdp_child_in_month(person, period, parameters)
    settled = reported > 0
    reimbursement = np.zeros(spm_unit.count)
    if nevada.any():
        reimbursement = spm_unit("nv_child_care_subsidies", period)
    nevada_amount = reimbursement
    if general.any():
        reimbursement = where(
            general, spm_unit("child_care_subsidies", period), reimbursement
        )
    can_reimburse = covered | spm_unit.project(general)
    gaps = settled * can_reimburse * max_(childcare - reported, 0)
    shown = spm_unit.sum(gaps)
    if (general & nevada).any():
        # The general total includes CCDP. Match its restricted part to
        # covered net costs first, then to the remaining covered bills.
        restricted = where(general & nevada, min_(reimbursement, nevada_amount), 0)
        matched = min_(restricted, spm_unit.sum(gaps * covered))
        bills = childcare * covered * ~settled
        total = spm_unit.sum(bills)
        share = bills / spm_unit.project(where(total > 0, total, 1))
        childcare = max_(childcare - spm_unit.project(restricted - matched) * share, 0)
        shown = shown - matched
        reimbursement = reimbursement - restricted
    reimbursement = max_(reimbursement - shown, 0)

    # Pay CCDP-eligible bills first. Split each group's reimbursement
    # proportionally, including when all bills fall in the second group.
    # Without itemized net costs, a general subsidy could have paid
    # any bill. Pool both groups to retain the proportional split.
    itemized = spm_unit.any((childcare > 0) & (reported >= 0))
    unallocated = general & ~itemized
    covered = covered | spm_unit.project(unallocated)
    childcare = where(settled, 0, childcare)
    first = spm_unit.sum(childcare * covered)
    other = spm_unit.sum(childcare * ~covered)
    cost = where(covered, spm_unit.project(first), spm_unit.project(other))
    payment = spm_unit.project(reimbursement) - where(
        covered, 0, spm_unit.project(first)
    )
    share = childcare / where(cost > 0, cost, 1)
    remaining = max_(childcare - max_(payment, 0) * share, 0)
    return where(spm_unit.project(entered), remaining, estimated)


def nv_tanf_second_parent_can_care(spm_unit, period, child, adult_age):
    """Identify children with two resident parents and one available to care.

    Earnings, hours, study, disability and other reported CCDF activities
    preserve the deduction when neither parent is available.
    """
    person = spm_unit.members
    year = period.this_year
    adult = person("age_in_month", period) >= adult_age
    passive = max_(person("passive_partnership_s_corp_income", year), 0)
    weekly = person("weekly_hours_worked_before_lsr", year)
    weekly_answer = has_entry(person, "weekly_hours_worked", year)
    # The public name also matches pre-response entries. Only read it
    # when supplied directly, to avoid calculating a labor supply response.
    if nv_tanf_has_input(person, "weekly_hours_worked", year):
        direct = weekly_answer & ~has_entry(
            person, "weekly_hours_worked_before_lsr", year
        )
        weekly = where(direct, person("weekly_hours_worked", year), weekly)
    monthly = person("monthly_hours_worked", year)
    program = person("is_in_work_program", period)
    works = (
        (person("employment_income_before_lsr", year) > 0)
        | (person("self_employment_income_before_lsr", year) != 0)
        | (person("sstb_self_employment_income_before_lsr", year) != 0)
        | (person("tanf_gross_earned_income", period) != 0)
        | (weekly > 0)
        | (person("farm_operations_income", year) != 0)
        | (person("partnership_income", year) > passive)
        | (person("partnership_self_employment_net_earnings", year) != 0)
        | (monthly > 0)
        | (person("hours_worked_last_week", year) > 0)
        | program
        | person("is_snap_employment_training_student", year)
        | (person("weekly_snap_work_program_hours", year) > 0)
    )
    studies = (
        person("is_full_time_student", year)
        | person("is_in_k12_school", year)
        | person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("is_snap_higher_ed_student", year)
        | person("is_in_secondary_school", year)
        | person("technical_institution_student", year)
        | person("four_year_college_student", year)
    )
    unable = (
        person("is_disabled", year)
        | person("is_permanently_and_totally_disabled", year)
        | person("is_incapable_of_self_care", year)
        | person("is_blind", year)
        | person("receives_ssi", period)
        | (person("social_security_disability", year) > 0)
    )
    # Missing hours and program participation can hide training. Only
    # this parent's own zero or false answer supports availability.
    answered = (
        (weekly_answer & (weekly == 0))
        | (has_entry(person, "monthly_hours_worked", year) & (monthly == 0))
        | (has_entry(person, "is_in_work_program", period) & ~program)
    )
    free = adult & answered & ~works & ~studies & ~unable

    unit = spm_unit.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    both = (first >= 0) & (second >= 0)
    both = both & (unit[first] == unit) & (unit[second] == unit)
    by_id = both & (free[first] | free[second])

    # With no links, infer parents only on a return without a third adult.
    tax = person.tax_unit
    couple = person("is_tax_unit_head_or_spouse", year)
    # Exclusion from the grant alone does not rule out a parent.
    # Explicit nonparent answers block only the shared-return inference.
    outside = person("nv_tanf_exclude_outside_earnings", period)
    nonparent = (has_entry(person, "is_parent", year) & ~person("is_parent", year)) | (
        ~person("nv_tanf_is_assistance_unit_member", period)
        & has_entry(person, "own_children_in_household", year)
        & (person("own_children_in_household", year) == 0)
    )
    no_ids = (person("parent_1_id", year) == 0) & (person("parent_2_id", year) == 0)
    by_return = (
        no_ids
        & ~couple
        & (tax.sum(couple) == 2)
        & (tax.max(where(couple, unit, -np.inf)) == unit)
        & (tax.min(where(couple, unit, np.inf)) == unit)
        & ~tax.any(adult & ~couple)
        & ~tax.any(couple & (outside | nonparent))
        & tax.any(couple & free)
    )
    other_reason = spm_unit.project(spm_unit("meets_ccdf_activity_test", year))
    return child & (by_id | by_return) & ~other_reason


def nv_tanf_has_input(entity, name, period):
    simulation = entity.simulation
    holder = simulation.get_holder(name)
    return period in holder.get_input_periods(simulation.branch_name)
