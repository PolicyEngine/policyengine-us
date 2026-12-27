from policyengine_us.model_api import *


class ca_tanf_earned_income(Variable):
    """CalWORKs counts half of the family's wages."""

    value_type = float
    entity = SPMUnit
    label = "California CalWORKs gross earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    adds = None

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["employment_income"]) / 2


class half_of_wages(Reform):
    def apply(self):
        self.update_variable(ca_tanf_earned_income)
