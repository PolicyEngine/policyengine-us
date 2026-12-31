from policyengine_us.model_api import *


class dc_power(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Program on Work, Employment, and Responsibility (POWER)"
    unit = USD
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52"
    defined_for = "dc_power_eligible"

    def formula(spm_unit, period, parameters):
        standard_payment = spm_unit("dc_power_standard_payment", period)
        countable_income = spm_unit("dc_power_countable_income", period)
        # The disregard is worked out for TANF's unit. That is also this unit if
        # nobody is left out for unemployment pay.
        same_unit = spm_unit("dc_power_assistance_unit_size", period) == spm_unit(
            "dc_tanf_assistance_unit_size", period
        )
        disregard = same_unit * spm_unit("dc_tanf_applicant_disregard", period)
        return max_(standard_payment - (countable_income - disregard), 0)
