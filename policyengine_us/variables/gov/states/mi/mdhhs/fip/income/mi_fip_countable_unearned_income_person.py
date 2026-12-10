from policyengine_us.model_api import *


class mi_fip_countable_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=8"
    )
    defined_for = StateCode.MI

    def formula(person, period, parameters):
        return person("tanf_gross_unearned_income", period)

    def formula_2017(person, period, parameters):
        return where(
            person("ssi", period) > 0, 0, person("tanf_gross_unearned_income", period)
        )
