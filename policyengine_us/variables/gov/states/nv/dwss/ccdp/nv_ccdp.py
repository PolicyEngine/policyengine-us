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
        year = period.this_year
        simulation = spm_unit.simulation
        holder = simulation.get_holder("pre_subsidy_childcare_expenses")
        # The annual input is authoritative even when it equals the default
        # equal split, or when only another child reports care hours.
        if year not in holder.get_input_periods(simulation.branch_name):
            eligible_child = person("nv_ccdp_eligible_child", period)
            in_care = (person("is_child", year) | eligible_child) & (
                person("childcare_hours_per_week", year) > 0
            )
            care_count = spm_unit.sum(in_care)
            pooled_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
            share = pooled_bill / max_(care_count, 1) / MONTHS_IN_YEAR
            expenses = where(
                spm_unit.project(care_count > 0),
                spm_unit.project(share) * in_care,
                expenses,
            )

        qualified = person("nv_ccdp_qualified_child", period)
        placed = person("nv_ccdp_protective_care_group", period) > 0
        return _reimbursement(spm_unit, period, parameters, expenses, qualified, placed)


def _reimbursement(spm_unit, period, parameters, expenses, payable_child, placed=False):
    # MS 163: subsidy = min(provider charge, state maximum rate) - family
    # copay. Convert the daily rate to a monthly cap using standard billed days.
    p = parameters(period).gov.states.nv.dwss.ccdp.billing
    daily_rate = spm_unit.members("nv_ccdp_provider_rate", period)
    monthly_max_rate = daily_rate * p.monthly_billed_days
    per_child_reimbursement = min_(expenses, monthly_max_rate) * payable_child
    ordinary = spm_unit.sum(per_child_reimbursement * np.logical_not(placed))
    placement = spm_unit.sum(per_child_reimbursement * placed)
    copay = spm_unit("nv_ccdp_copay", period)
    return max_(ordinary - copay, 0) + placement
