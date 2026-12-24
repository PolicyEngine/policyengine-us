from policyengine_us.model_api import *


class wa_birth_to_three_eceap_age_months(Variable):
    value_type = float
    entity = Person
    label = "Age in months at application for Washington Birth to Three ECEAP"
    definition_period = MONTH
    documentation = "When age at application is unavailable, use annual age in months."
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.578"

    def formula(person, period, parameters):
        return person("age", period.this_year) * MONTHS_IN_YEAR
