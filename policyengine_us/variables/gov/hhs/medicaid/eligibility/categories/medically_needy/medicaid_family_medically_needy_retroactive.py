from policyengine_us.model_api import *


class medicaid_family_medically_needy_retroactive(Variable):
    entity = Person
    value_type = bool
    label = "Family Medicaid budget is in the retroactive application period"
    definition_period = MONTH
    reference = "https://www.chfs.ky.gov/agencies/dcbs/Documents/OMVOLIVB.pdf#page=91"

    def formula(person, period, parameters):
        return False
