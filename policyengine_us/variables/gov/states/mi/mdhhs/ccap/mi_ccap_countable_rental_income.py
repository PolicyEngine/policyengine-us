from policyengine_us.model_api import *


class mi_ccap_countable_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Michigan CDC countable rental income"
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/504.pdf#page=4"
    )

    def formula(person, period, parameters):
        return max_(person("rental_income", period), 0)
