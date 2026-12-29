from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.alimony_agreement_adopts_repeal import (
    alimony_under_old_rules,
)


class taxable_alimony_income(Variable):
    value_type = float
    entity = Person
    label = "Taxable alimony income"
    unit = USD
    documentation = (
        "Alimony from a pre-2019 agreement is taxable unless a post-2018 "
        "modification expressly adopts the repeal."
    )
    definition_period = YEAR
    reference = "https://www.irs.gov/taxtopics/tc452"

    def formula(person, period, parameters):
        alimony_income = person("alimony_income", period)
        taxable = alimony_under_old_rules(person, period, parameters)
        return alimony_income * taxable
