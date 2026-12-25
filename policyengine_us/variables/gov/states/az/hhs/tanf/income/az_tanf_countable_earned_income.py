from policyengine_us.model_api import *


class az_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        # Sum person-level earned income after $90 flat and 30% disregards
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        earned = person("az_tanf_earned_income_after_disregard_person", period)
        after_disregards = where(
            spm_unit.any(children),
            spm_unit.sum(earned * children),
            spm_unit.sum(earned),
        )
        # Subtract dependent care deduction
        care_deduction = spm_unit("az_tanf_dependent_care_deduction", period)
        return max_(after_disregards - care_deduction, 0)
