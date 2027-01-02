import numpy as np
from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported as has_entry
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    nv_ccdp_child_in_month,
)


class nv_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF unreimbursed dependent care deduction"
    documentation = (
        "Report necessary care net of reimbursement for each child, including "
        "zero. Otherwise, general aid is split by bill when coverage differs "
        "and no positive net costs are supplied. Nevada aid cannot explain a lower "
        "net cost for an uncovered child. A-660.2 places the second-parent "
        "bar only in the SNAP column. TANF requires care to be necessary "
        "for employment."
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
        # A-332(5) keeps the child through the first SSI payment month.
        child_in_grant = eligible_child
        if period.start >= instant("2024-11-01"):
            child_in_grant = eligible_child & ~nv_tanf_on_ssi(person, period)

        estimated = child_in_grant * out_of_pocket + eligible_adult * adult_care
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
                spm_unit.any(child_in_grant)
                & ~spm_unit.any(minor & ~eligible_child)
                & ~spm_unit.any((childcare > 0) | (reported >= 0))
            )
            deduction += use_unit_total * max_(
                spm_unit("childcare_expenses", period), 0
            )
        return deduction


def nv_tanf_on_ssi(person, period):
    # A missing prior answer does not establish a new payment.
    prior = period.last_month
    first = has_entry(person, "receives_ssi", prior) & ~person("receives_ssi", prior)
    return person("receives_ssi", period) & ~first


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
    aid = spm_unit.project(reimbursement)
    bill_total = where(
        covered,
        spm_unit.project(spm_unit.sum(childcare * covered)),
        spm_unit.project(spm_unit.sum(childcare)),
    )
    fair = aid * childcare / where(bill_total > 0, bill_total, 1)
    gap = max_(childcare - reported, 0)
    # Even a gap equal to the subsidy can reflect unnecessary care.
    gaps = settled * can_reimburse * min_(gap, fair)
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
    # Without positive net costs, a general subsidy could have paid
    # any bill. Pool both groups to retain the proportional split.
    itemized = spm_unit.any((childcare > 0) & (reported > 0))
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


def nv_tanf_has_input(entity, name, period):
    simulation = entity.simulation
    holder = simulation.get_holder(name)
    return period in holder.get_input_periods(simulation.branch_name)
