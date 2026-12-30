from policyengine_us.model_api import *


class nc_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "North Carolina TANF eligible"
    definition_period = MONTH
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        is_demographically_eligible = spm_unit("nc_demographic_tanf_eligible", period)
        is_income_eligible = spm_unit("nc_tanf_income_eligible", period)
        is_resources_eligible = spm_unit("nc_tanf_resources_eligible", period)

        application = spm_unit("nc_tanf_application_month", period.this_year)
        return (
            (application <= period.start.month)
            & is_income_eligible
            & is_demographically_eligible
            & is_resources_eligible
        )
