from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.la.ldoe.ccap._charges import monthly_charge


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
        daily_copay = spm_unit("la_ccap_daily_copay", period)
        total_copay = spm_unit("la_ccap_total_copay", period)
        monthly_expense = monthly_charge(person, period)
        capped_charge = min_(monthly_expense, daily_rate * monthly_days)
        # Limit each fee to the child's bill before applying the family cap.
        child_copay = min_(spm_unit.project(daily_copay) * copay_days, capped_charge)
        family_copay = min_(spm_unit.sum(child_copay), total_copay)
        return max_(spm_unit.sum(capped_charge) - family_copay, 0)
