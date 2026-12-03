from policyengine_us.model_api import *


class nv_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF unreimbursed dependent care deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        # PDF pages 25-26
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=25"
    )

    def formula_2020_12_31(spm_unit, period, parameters):
        nv = parameters(period).gov.states.nv
        person = spm_unit.members
        age = person("monthly_age", period)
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
                spm_unit, period, nv.dwss, childcare
            )
        adult_care = max_(person("care_expenses", period), 0)
        estimated = eligible_child * out_of_pocket + eligible_adult * adult_care
        deduction = spm_unit.sum(
            where(
                reported >= 0, reported * (eligible_child | eligible_adult), estimated
            )
        )

        # A reported unit total can be used when child costs are unattributed
        # and the unit has no age- or membership-ineligible minor.
        if nv_tanf_has_input(spm_unit, "childcare_expenses", period.this_year):
            minor = age < adult_age
            use_unit_total = (
                spm_unit.any(eligible_child)
                & ~spm_unit.any(minor & ~eligible_child)
                & ~spm_unit.any((childcare > 0) | (reported >= 0))
            )
            deduction += use_unit_total * max_(
                spm_unit("childcare_expenses", period), 0
            )
        return deduction


def nv_tanf_childcare_after_reimbursement(spm_unit, period, dwss, childcare):
    year = period.this_year
    ccdp_eligibility = getattr(getattr(dwss, "ccdp", None), "eligibility", None)
    has_ccdp_estimate = hasattr(ccdp_eligibility, "child_age_limit")
    if nv_tanf_has_input(spm_unit, "child_care_subsidies", year):
        reimbursement = spm_unit("child_care_subsidies", period)
        reimbursable = childcare
    elif nv_tanf_has_input(spm_unit, "nv_child_care_subsidies", year):
        reimbursement = spm_unit("nv_child_care_subsidies", period)
        reimbursable = childcare
    elif has_ccdp_estimate or nv_tanf_has_input(spm_unit, "nv_ccdp", period):
        reimbursement = spm_unit("nv_ccdp", period)
        # CCDP reports a unit amount. Allocate it in proportion to the
        # expenses for CCDP-eligible children.
        reimbursable = childcare
        if has_ccdp_estimate:
            eligible_cost = childcare * spm_unit.members(
                "nv_ccdp_eligible_child", period
            )
            reimbursable = where(
                spm_unit.project(spm_unit.sum(eligible_cost) > 0),
                eligible_cost,
                childcare,
            )
    else:
        return childcare

    reimbursable_total = spm_unit.project(spm_unit.sum(reimbursable))
    share = reimbursable / where(reimbursable_total > 0, reimbursable_total, 1)
    return max_(childcare - spm_unit.project(max_(reimbursement, 0)) * share, 0)


def nv_tanf_has_input(entity, name, period):
    simulation = entity.simulation
    holder = simulation.get_holder(name)
    return period in holder.get_input_periods(simulation.branch_name)
