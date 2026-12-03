from policyengine_us.model_api import *


class ssi_public_institution_exclusion_applies(Variable):
    value_type = bool
    entity = Person
    label = "Public institution residence bars SSI for the month"
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-20/section-416.211"

    def formula_1974_01_01(person, period, parameters):
        return person("ssi_in_public_institution_full_month", period) & ~person(
            "ssi_medical_facility_rate_applies", period
        )
