from policyengine_us.model_api import *


class pr_mortgage_deduction_prior_year_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Puerto Rico home mortgage deduction limit from an earlier year"
    documentation = (
        "The highest amount, among the three preceding taxable years, of 30% "
        "of the filer's adjusted gross income plus income excluded or exempt "
        "from it. Enter the 30% limit itself, not the income."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://hacienda.pr.gov/sites/default/files/inst_individuals_2023.pdf#page=23"
    )
