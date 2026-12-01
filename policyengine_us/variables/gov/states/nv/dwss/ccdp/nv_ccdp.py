from policyengine_us.model_api import *


class nv_ccdp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Nevada CCDP benefit amount"
    definition_period = MONTH
    defined_for = "nv_ccdp_eligible"
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=29"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        expenses = person("pre_subsidy_childcare_expenses", period)
        eligible_child = person("nv_ccdp_eligible_child", period)
        return _reimbursement(spm_unit, period, parameters, expenses, eligible_child)

    def formula_2024_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        expenses = person("pre_subsidy_childcare_expenses", period)
        eligible_child = person("nv_ccdp_eligible_child", period)
        year = period.this_year
        is_child = person("is_child", year)
        has_hours = person("childcare_hours_per_week", year) > 0
        in_care = (is_child | eligible_child) & has_hours
        count_in_care = spm_unit.sum(in_care)
        unit_has_hours = count_in_care > 0

        # MS 163 and 632: reimburse care for each child who receives it.
        # Reallocate a pooled bill among children with care hours. Keep
        # reported per-child charges and the default split when hours are absent.
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        count_children = spm_unit.sum(is_child)
        default_share = spm_unit.project(unit_bill / max_(count_children, 1)) * is_child
        annual_expenses = person("pre_subsidy_childcare_expenses", year)
        uses_default_split = spm_unit.all(
            annual_expenses == default_share.astype(annual_expenses.dtype)
        )
        share_in_care = unit_bill / max_(count_in_care, 1) / MONTHS_IN_YEAR
        expenses = where(
            spm_unit.project(unit_has_hours & uses_default_split),
            spm_unit.project(share_in_care),
            expenses,
        )

        unit_income_eligible = spm_unit("nv_ccdp_income_eligible", period)
        protective_child = person("nv_ccdp_protective_care_income_eligible", period)
        payable_child = (
            eligible_child
            & (in_care | ~spm_unit.project(unit_has_hours))
            & (spm_unit.project(unit_income_eligible) | protective_child)
        )
        return _reimbursement(spm_unit, period, parameters, expenses, payable_child)


def _reimbursement(spm_unit, period, parameters, expenses, payable_child):
    # MS 163: subsidy = min(provider charge, state maximum rate) - family
    # copay. Convert the daily rate to a monthly cap using standard billed days.
    p = parameters(period).gov.states.nv.dwss.ccdp.billing
    daily_rate = spm_unit.members("nv_ccdp_provider_rate", period)
    monthly_max_rate = daily_rate * p.monthly_billed_days
    per_child_reimbursement = min_(expenses, monthly_max_rate) * payable_child
    total_reimbursement = spm_unit.sum(per_child_reimbursement)
    copay = spm_unit("nv_ccdp_copay", period)
    return max_(total_reimbursement - copay, 0)
