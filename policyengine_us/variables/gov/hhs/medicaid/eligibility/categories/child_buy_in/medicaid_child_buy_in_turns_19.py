from policyengine_us.model_api import *


class medicaid_child_buy_in_turns_19(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Nineteenth birthday this month for the Medicaid child buy-in"
    documentation = (
        "Report the birthday month in Texas and North Dakota when age is already "
        "19. Use monthly_age to supply ages before and after the birthday."
    )
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-107",
    )

    def formula(person, period, parameters):
        return False
