from policyengine_us.model_api import *


def has_annual_work_first_input(spm_unit, variable, period):
    simulation = spm_unit.simulation
    holder = simulation.get_holder(variable)
    return period.this_year in holder.get_input_periods(simulation.branch_name)


class nc_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "North Carolina TANF eligible"
    definition_period = YEAR
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        return spm_unit("nc_tanf_monthly_eligible", period, options=[ADD]) > 0
