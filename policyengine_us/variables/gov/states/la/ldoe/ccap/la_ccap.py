from policyengine_us.model_api import *


class la_ccap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana Child Care Assistance Program benefit"
    unit = USD
    reference = "https://www.doa.la.gov/media/043btqeh/28v165.docx"
    defined_for = "la_ccap_eligible"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        daily_rate = person("la_ccap_daily_rate", period)
        monthly_days = person("la_ccap_monthly_days", period)
        copay_days = person("la_ccap_copay_days", period)
        total_copay_days = spm_unit.sum(copay_days)
        total_copay = spm_unit("la_ccap_total_copay", period)
        # Allocate the family fee equally across children with a monthly fee.
        # For earlier daily fees, allocate in proportion to billed days.
        copay_per_day = total_copay / where(total_copay_days > 0, total_copay_days, 1)
        child_copay = spm_unit.project(copay_per_day) * copay_days
        monthly_expense = person("pre_subsidy_childcare_expenses", period)
        capped_charge = min_(monthly_expense, daily_rate * monthly_days)
        per_child = max_(capped_charge - child_copay, 0)
        return spm_unit.sum(per_child)
