from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_eligible import (
    has_annual_work_first_input,
)


class nc_tanf_monthly_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "North Carolina TANF eligible"
    definition_period = MONTH
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        if has_annual_work_first_input(spm_unit, "nc_tanf_eligible", period):
            return spm_unit("nc_tanf_eligible", period.this_year)

        is_demographically_eligible = spm_unit(
            "nc_tanf_monthly_demographic_eligible", period
        )
        is_income_eligible = spm_unit("nc_tanf_monthly_income_eligible", period)
        is_resources_eligible = spm_unit("nc_tanf_resources_eligible", period)

        return is_income_eligible & is_demographically_eligible & is_resources_eligible
