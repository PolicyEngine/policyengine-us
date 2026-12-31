from policyengine_us.model_api import *


class de_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/detanfstateplan2017.pdf#page=6",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        # DSSM 4004.4 excludes denied earnings from the care deduction.
        person = spm_unit.members
        earnings = person("de_tanf_countable_earned_income_person", period)
        denied = person("de_tanf_earned_income_disregard_denied", period)
        allowed_earnings = spm_unit.sum(earnings * ~denied)
        dependent_care = spm_unit("de_tanf_dependent_care_deduction", period)
        return spm_unit.sum(earnings) - min_(allowed_earnings, dependent_care)
