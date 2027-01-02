from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_property_sales_while_apart(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate net gain or loss on property sales while apart"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Net gain or loss from sales or exchanges of property (PA-1000 line 8) "
        "while living apart from the claimant. Enter a loss as a negative amount. "
        "Omit this amount from all other while-apart entries. It adjusts only "
        "the other spouse's claim. On a joint return the head is the claimant."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=8",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=39",
    )
