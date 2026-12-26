from policyengine_us.model_api import *


class ok_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma State Supplemental Payment non-income eligibility"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5"
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        arrangement = person("ssi_federal_living_arrangement", period)
        in_facility = person("ssi_lives_in_medical_treatment_facility", period) | (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        # OAC 340:15-1-5(d) and 340:15-1-4(8) bar inclusion in both benefits.
        # Use reported inclusion because calculated TANF depends on SSP.
        return (
            person("is_ssi_eligible", period)
            & ~person("ok_ssp_included_in_tanf_benefit", period.this_year)
            & ~in_facility
            & ~person("is_incarcerated", period)
            & ~person("ok_ssp_is_excluded", period)
            & person("takes_up_ssi_if_eligible", period.this_year)
        )
