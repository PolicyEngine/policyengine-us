from policyengine_us.model_api import *


class nc_tanf_in_high_school(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "In high school for North Carolina Work First"
    documentation = "Defaults to the annual secondary school input. Override for months in which attendance changes."
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1"

    def formula(person, period, parameters):
        return person("is_in_secondary_school", period.this_year)
