from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_eligible import (
    has_annual_work_first_input,
)


class nc_tanf_monthly_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "North Carolina Demographic eligibility for TANF"
    documentation = "Whether any person in a family applying for the Temporary Assistance for Needy Families program meets demographic requirements."
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        if has_annual_work_first_input(
            spm_unit, "nc_demographic_tanf_eligible", period
        ):
            return spm_unit("nc_demographic_tanf_eligible", period.this_year)

        is_child = spm_unit.members("nc_tanf_is_dependent_child", period)

        household_size = spm_unit("nc_tanf_household_size", period)

        return (spm_unit.nb_persons() > 1) & spm_unit.any(is_child) & (household_size > 0)
