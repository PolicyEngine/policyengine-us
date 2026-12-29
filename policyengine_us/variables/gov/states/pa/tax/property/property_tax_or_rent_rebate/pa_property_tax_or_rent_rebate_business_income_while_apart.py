from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_business_income_while_apart(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate business income earned while apart"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Signed net PA-1000 line 10 business income or loss earned while "
        "living apart from the claimant. Report this amount before applying "
        "the business income floor and omit it from other income while apart. "
        "If zero, use any negative amount from that input."
    )
    reference = (
        # PDF pages 8-9
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=8"
    )
