from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_income_while_apart(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate income earned or received while apart"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Pennsylvania rebate income earned or received while living apart, "
        "excluding death benefits. Report signed business income separately "
        "with pa_property_tax_or_rent_rebate_business_income_while_apart. "
        "Report property sale gains and losses only in "
        "pa_property_tax_or_rent_rebate_property_sales_while_apart. "
        "A negative amount here defaults to a business loss while apart. "
        "The timing inputs adjust the other spouse's claim when they share a "
        "modeled household. On a joint tax return, the tax-unit head is the "
        "claimant. Without timing entries, the spouse's full year of income "
        "counts when the spouses live together."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=9"
    )
