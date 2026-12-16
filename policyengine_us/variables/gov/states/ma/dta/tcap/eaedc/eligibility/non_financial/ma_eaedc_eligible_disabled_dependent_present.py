from policyengine_us.model_api import *


def eligible_disabled_dependent(person, period, parameters):
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.income
    disabled = person("is_disabled", period)
    dependent = person("is_tax_unit_dependent", period)
    earned_income = person("ma_tcap_gross_earned_income", period)
    return disabled & dependent & (earned_income < p.disabled_limit)


class ma_eaedc_eligible_disabled_dependent_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Disabled dependent present for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-340"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        return spm_unit.any(
            member & eligible_disabled_dependent(person, period, parameters)
        )
