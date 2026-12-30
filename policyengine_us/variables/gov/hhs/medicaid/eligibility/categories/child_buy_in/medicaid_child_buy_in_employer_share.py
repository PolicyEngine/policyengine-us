from policyengine_us.model_api import *


class medicaid_child_buy_in_employer_share(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Employer-paid share of available family coverage for child Medicaid"
    documentation = (
        "Share of the annual family premium paid by the parent's employer for an "
        "available plan covering this child. Enter zero if no such plan is "
        "available."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396a#cc"

    def formula(person, period, parameters):
        return 0
