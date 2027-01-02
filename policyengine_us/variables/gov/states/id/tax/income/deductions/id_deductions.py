from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tax.income.deductions._id_non_itemizer_charity import (
    id_non_itemizer_charitable_deduction,
)


class id_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022/",  # (j)
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=10",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_11-15-2021.pdf#page=10",
        "https://tax.idaho.gov/pressrelease/idaho-taxpayers-can-claim-some-2021-charitable-contributions-without-itemizing/",
    )
    defined_for = StateCode.ID

    def formula(tax_unit, period, parameters):
        itm_ded = tax_unit("id_itemized_deductions", period)
        std_ded = tax_unit(
            "standard_deduction", period
        ) + id_non_itemizer_charitable_deduction(tax_unit, period, parameters)
        itemizes = tax_unit("id_itemizes", period)
        # The election accounts for both health and long-term care premium subtractions.
        # Qualified business income and Schedule 1-A deductions are separate.
        return where(itemizes, itm_ded, std_ded)
