from policyengine_us.model_api import *


class ma_eaedc_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Massachusetts EAEDC dependent care deduction"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275"  # (A)
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["ma_eaedc_dependent_care_deduction_person"])

    def formula_2025_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        deduction = person("ma_eaedc_dependent_care_deduction_person", period)
        return spm_unit.sum(where(member, deduction, 0))
