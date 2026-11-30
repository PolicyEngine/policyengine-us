from policyengine_us.model_api import *

from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    ny_uses_itemized_deductions,
)


class ny_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY income deductions"
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/613"
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        return max_(
            tax_unit("ny_itemized_deductions", period),
            tax_unit("ny_standard_deduction", period),
        )

    def formula_2018(tax_unit, period, parameters):
        itemized = tax_unit("ny_itemized_deductions", period)
        standard = tax_unit("ny_standard_deduction", period)
        return where(
            ny_uses_itemized_deductions(tax_unit, period, parameters),
            max_(itemized, standard),
            standard,
        )
