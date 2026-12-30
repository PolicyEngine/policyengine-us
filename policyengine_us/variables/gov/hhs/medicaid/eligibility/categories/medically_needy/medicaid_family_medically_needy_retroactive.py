from policyengine_us.model_api import *


class medicaid_family_medically_needy_retroactive(Variable):
    entity = Person
    value_type = bool
    label = "Family Medicaid budget is in the retroactive application period"
    definition_period = MONTH
    documentation = (
        "For Washington, identify each requested month before the supplied "
        "application month. The separate base period can span at most three "
        "prior months within this simulation year."
    )
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/Documents/OMVOLIVB.pdf#page=91",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=182-519-0110",
    )

    def formula(person, period, parameters):
        return False
