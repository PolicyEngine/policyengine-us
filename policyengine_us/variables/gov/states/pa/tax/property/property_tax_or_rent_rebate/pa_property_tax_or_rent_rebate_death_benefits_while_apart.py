from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_death_benefits_while_apart(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate death benefit payments received while apart"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Portion of this person's gross PA-1000 death benefits received while "
        "living apart from their spouse. Supply it when spouses share a "
        "modeled household. It is excluded on the other spouse's claim before "
        "applying the death benefit exclusion. On a joint tax return, the "
        "tax-unit head is the claimant."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=9"
    )
