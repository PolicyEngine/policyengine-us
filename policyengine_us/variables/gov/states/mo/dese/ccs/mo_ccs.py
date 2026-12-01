from policyengine_us.model_api import *


class mo_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Missouri Child Care Subsidy benefit amount"
    definition_period = MONTH
    defined_for = "mo_ccs_eligible"
    reference = "https://www.law.cornell.edu/regulations/missouri/5-CSR-25-200-060"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mo.dese.ccs
        # Reimbursement is paid per child at a daily rate for each day of care,
        # capped at the family's child care charges.
        person = spm_unit.members
        daily_benefit = person("mo_ccs_maximum_daily_benefit", period)
        year = period.this_year
        days = person("childcare_attending_days_per_month", year)
        bill_share = person("pre_subsidy_childcare_expenses", year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        is_child = person("is_child", year)
        eligible_child = person("mo_ccs_eligible_child", period)
        in_care = (is_child | eligible_child) & (days > 0)
        count_in_care = spm_unit.sum(in_care)

        # Split a pooled bill among children with days of care. Use the existing
        # shares for itemized bills or when no child has days of care.
        child_count = spm_unit.sum(is_child)
        even_share = spm_unit.project(unit_bill / max_(child_count, 1)) * is_child
        itemized_bill = spm_unit.any(bill_share != even_share.astype(bill_share.dtype))
        use_attendance = (
            p.payment_rules_in_effect
            & (unit_bill > 0)
            & ~itemized_bill
            & (count_in_care > 0)
        )
        attending_share = spm_unit.project(unit_bill / max_(count_in_care, 1)) * in_care
        monthly_bill_share = where(
            spm_unit.project(use_attendance),
            attending_share / MONTHS_IN_YEAR,
            bill_share / MONTHS_IN_YEAR,
        )
        per_child_reimbursement = min_(daily_benefit * days, monthly_bill_share)
        total_reimbursement = spm_unit.sum(per_child_reimbursement)
        copay = spm_unit("mo_ccs_copay", period)

        # Transitional Child Care families are funded at a reduced share of the
        # base rate remaining after the sliding fee is subtracted (5 CSR
        # 25-200.060(4)(C) Transitional Child Care and Manual 2010.045.00: DESE
        # funds the percentage "of the remaining state base rate"). Traditional
        # families are funded at the full rate, so the multiplier is 1 and the
        # order has no effect.
        adjusted_income = spm_unit("mo_ccs_adjusted_income", period)
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        fpl_ratio = where(monthly_fpg > 0, adjusted_income / monthly_fpg, 0)
        funding_rate = p.transitional.funding_rate.calc(fpl_ratio)
        # Protective-services cases use the full standard funding rate.
        protective = spm_unit.any(person("mo_ccs_protective_services", period))
        funding_rate = where(
            p.payment_rules_in_effect & protective,
            p.transitional.funding_rate.amounts[0],
            funding_rate,
        )
        return funding_rate * max_(total_reimbursement - copay, 0)
