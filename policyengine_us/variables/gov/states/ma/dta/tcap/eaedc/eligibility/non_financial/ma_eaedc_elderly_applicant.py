from policyengine_us.model_api import *


class ma_eaedc_elderly_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Massachusetts EAEDC elderly category"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=58"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        elderly = person("monthly_age", period) >= p.elderly
        verified = person("ma_eaedc_ssi_application_pending_or_denied", period)
        receives_ssi = person("receives_ssi", period)
        return elderly & verified & ~receives_ssi
