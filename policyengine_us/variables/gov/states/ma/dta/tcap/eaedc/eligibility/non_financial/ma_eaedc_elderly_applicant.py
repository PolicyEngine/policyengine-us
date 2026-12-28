from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.eligibility.non_financial.ma_eaedc_individual_applicant import (
    eaedc_input_entered,
)


class ma_eaedc_elderly_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Massachusetts EAEDC elderly category"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=58"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        elderly = person("age_in_month", period) >= p.elderly
        verified = person("ma_eaedc_ssi_application_pending_or_denied", period)
        receives_ssi = person("receives_ssi", period)
        entered = eaedc_input_entered(
            person, period, "ma_eaedc_ssi_application_pending_or_denied"
        )
        modeled = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_ssi_eligible", period
        )
        return elderly & where(entered, verified & ~receives_ssi, modeled)
