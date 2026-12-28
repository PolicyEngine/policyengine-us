from policyengine_us.model_api import *


class il_tanf_countable_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("il_tanf_adult_in_filing_unit", period)
        gross_earned_income = person("il_tanf_gross_earned_income", period)
        return spm_unit.sum(adult * gross_earned_income)
