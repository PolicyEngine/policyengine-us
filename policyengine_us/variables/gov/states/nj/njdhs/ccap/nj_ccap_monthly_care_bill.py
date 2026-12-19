from policyengine_us.model_api import *


class nj_ccap_monthly_care_bill(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Jersey CCAP monthly pre-subsidy care bill"
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = "Uses the annual SPM-unit expense divided by 12 when no monthly bill is supplied."

    def formula(spm_unit, period, parameters):
        annual_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period.this_year
        )
        return annual_expenses / MONTHS_IN_YEAR
