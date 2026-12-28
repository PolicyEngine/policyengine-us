from policyengine_us.model_api import *


def has_caretaker_family(spm_unit, person, period, parameters, included):
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
    dependent = person("ma_eaedc_eligible_dependent", period)
    custody = person("ma_eaedc_caretaker_custody_eligible", period)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    adult = person("age_in_month", period) >= p.caretaker
    return spm_unit.any(included & dependent & custody) & spm_unit.any(
        included & adult & head_or_spouse
    )


class ma_eaedc_eligible_caretaker_family(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible caretaker family for the Massachusetts EAEDC"
    definition_period = MONTH
    # PDF pages 114–115
    reference = "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114"
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        return has_caretaker_family(spm_unit, person, period, parameters, member)
