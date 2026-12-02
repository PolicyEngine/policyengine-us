from policyengine_us.model_api import *


class ma_eaedc_eligible_caretaker_family(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible caretaker family for the Massachusetts EAEDC"
    definition_period = MONTH
    # PDF pages 114–115
    reference = "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114"
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        person = spm_unit.members
        eligible_dependent = person("ma_eaedc_eligible_dependent", period)
        custody_eligible = person("ma_eaedc_caretaker_custody_eligible", period)
        eligible_dependent_present = spm_unit.any(eligible_dependent & custody_eligible)

        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age = person("monthly_age", period)
        age_eligible_caretaker = age >= p.caretaker
        eligible_caretaker_present = spm_unit.any(
            age_eligible_caretaker & head_or_spouse
        )
        return eligible_dependent_present & eligible_caretaker_present
