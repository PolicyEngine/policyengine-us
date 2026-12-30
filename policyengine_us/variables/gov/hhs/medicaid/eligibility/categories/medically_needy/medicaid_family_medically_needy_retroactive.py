from policyengine_us.model_api import *


class medicaid_family_medically_needy_retroactive(Variable):
    entity = Person
    value_type = bool
    label = "Family Medicaid budget is in the retroactive application period"
    definition_period = MONTH
    documentation = (
        "Identify requested months before the application in this year. "
        "In Georgia, use separate monthly budgets. In Maryland report only "
        "months with covered expenses. In Iowa mark the first month of "
        "covered care and in Virginia confirm a covered service in the prior "
        "period. Virginia assumes no overlap with an earlier met spenddown. "
        "In Washington identify each month of the separate prior budget."
    )
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/Documents/OMVOLIVB.pdf#page=91",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=182-519-0110",
    )

    def formula(person, period, parameters):
        return False
