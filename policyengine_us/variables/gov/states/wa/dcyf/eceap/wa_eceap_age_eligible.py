from policyengine_us.model_api import *


class wa_eceap_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Age-eligible for Washington ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=110-425-0080",
    )

    def formula(person, period, parameters):
        # Annual age approximates the August 31 cutoff, including children
        # who turn five during the school year. Kindergarten entry ends ECEAP.
        age = person("age", period.this_year)
        began_kindergarten = person("wa_eceap_has_begun_kindergarten", period)
        p = parameters(period).gov.states.wa.dcyf.eceap
        return p.age_range.calc(age) & ~began_kindergarten
