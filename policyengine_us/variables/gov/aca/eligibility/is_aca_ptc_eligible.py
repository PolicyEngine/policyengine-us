from policyengine_us.model_api import *


class is_aca_ptc_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for ACA premium tax credit and pays ACA premium"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-1",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-2#b",
    )

    def formula(person, period, parameters):
        return person("pays_aca_premium", period) & person(
            "is_aca_ptc_eligible_before_premium", period
        )
