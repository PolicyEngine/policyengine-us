from policyengine_us.model_api import *


class ms_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=470",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=469",
    )

    def formula(spm_unit, period, parameters):
        # MDHS TANF Policy Manual, Volume III, Chapter 6, Budgeting Net
        # Monthly Earned Income: from the monthly earned income of each
        # individual, deduct (a) a standard $90 for work expenses and then
        # (b) the actual cost of care for each dependent child or
        # incapacitated adult in the budget.
        p = parameters(period).gov.states.ms.dhs.tanf.income.deductions
        person = spm_unit.members
        gross_earned = person("ms_tanf_gross_earned_income", period)
        earned_after_work_expense = spm_unit.sum(max_(gross_earned - p.work_expense, 0))
        # The manual deducts dependent care from the earnings of the
        # individual who pays it. PolicyEngine does not record which earner
        # pays, so the unit's care costs come off the unit's earnings after
        # the per-earner $90.
        in_case = person("ms_tanf_is_assistance_unit_member", period)
        # Only care for people in the budget counts. Split what the household
        # pays by each child's bill. If no bill names a child, all of it counts.
        # Subsidies are known only for the whole household, so they lower each
        # child's share alike.
        bill = person("pre_subsidy_childcare_expenses", period)
        total_bill = spm_unit.sum(bill)
        unit_share = where(
            total_bill > 0,
            spm_unit.sum(bill * in_case) / where(total_bill > 0, total_bill, 1),
            1,
        )
        childcare_expenses = spm_unit("childcare_expenses", period) * unit_share
        adult_care_expenses = spm_unit.sum(
            where(in_case, person("care_expenses", period, options=[DIVIDE]), 0)
        )
        dependent_care = childcare_expenses + adult_care_expenses
        return max_(earned_after_work_expense - dependent_care, 0)
