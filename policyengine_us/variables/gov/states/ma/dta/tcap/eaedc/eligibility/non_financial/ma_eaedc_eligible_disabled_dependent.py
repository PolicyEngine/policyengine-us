from policyengine_us.model_api import *


class ma_eaedc_eligible_disabled_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Disabled dependent whose carer can qualify for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-340",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-620",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.income
        disabled = person("is_disabled", period.this_year)
        dependent = person("is_tax_unit_dependent", period.this_year)
        earned_income = person("ma_tcap_gross_earned_income", period)
        return disabled & dependent & (earned_income < p.disabled_limit)
