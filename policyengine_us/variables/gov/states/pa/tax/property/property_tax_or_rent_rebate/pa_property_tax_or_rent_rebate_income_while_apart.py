from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_income_while_apart(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate income earned or received while apart"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Portion of this person's annual Pennsylvania rebate income, excluding "
        "death benefits, earned or received while living apart from their spouse. "
        "Supply it when spouses share a modeled household but head distinct tax "
        "units. It is excluded on the other spouse's claim. Defaults to zero."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=9"
    )
