from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.wic._countable_income import wic_income_parts


class wic_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "WIC countable income"
    documentation = "SPM unit income counted for WIC direct income eligibility"
    reference = "https://www.ecfr.gov/current/title-7/section-246.7#p-246.7(d)(2)(ii)"

    def formula(spm_unit, period, parameters):
        personal, shared = wic_income_parts(spm_unit, period, parameters)
        return spm_unit.sum(personal) + shared
