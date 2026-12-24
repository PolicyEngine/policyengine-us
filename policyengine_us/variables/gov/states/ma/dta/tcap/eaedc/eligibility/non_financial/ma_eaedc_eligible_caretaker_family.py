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
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        ward = person("ma_eaedc_eligible_dependent", period)
        custody = person("ma_eaedc_caretaker_custody_eligible", period)
        adult = person("age_in_month", period) >= p.caretaker
        caretaker = adult & person("is_tax_unit_head_or_spouse", period.this_year)
        # A missing verification closes the case even if that ward is excluded.
        return (
            spm_unit.any(member & ward)
            & ~spm_unit.any(ward & ~custody)
            & spm_unit.any(member & caretaker)
            & ~spm_unit.any(
                ~ward & person("ma_tafdc_eligible_dependent", period.this_year)
            )
        )
