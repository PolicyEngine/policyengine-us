from policyengine_us.model_api import *


class taxable_annuity_income(Variable):
    value_type = float
    entity = Person
    label = "taxable annuity income"
    unit = USD
    documentation = (
        "Taxable income from annuities bought outside a retirement plan. "
        "Distributions from retirement plans belong in the retirement "
        "distribution inputs instead."
    )
    definition_period = YEAR
