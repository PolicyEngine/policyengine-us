from policyengine_us.model_api import *
from policyengine_us.tools.itemization_inputs import apply_partial_input
from policyengine_us.tools.state_itemization import (
    joint_itemization_is_enabled,
    state_itemization_uses_itemized,
)

from policyengine_us.variables.gov.states.tax.income.state_deduction_method import (
    StateDeductionMethod,
)


class ny_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes New York deductions"
    documentation = (
        "New York allows an independent state election from 2018. Under Tax "
        "Law section 613 the department recomputes a smaller itemized "
        "deduction using the standard deduction."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/TAX/613"

    def formula(tax_unit, period, parameters):
        federal_itemizes = tax_unit("tax_unit_itemizes", period)
        standard_deduction = tax_unit("ny_standard_deduction", period)
        itemized_deductions = tax_unit("ny_itemized_deductions", period)
        itemizes = federal_itemizes & (itemized_deductions >= standard_deduction)
        return apply_partial_input(tax_unit, period, "ny_itemizes", itemizes)

    def formula_2018(tax_unit, period, parameters):
        standard = tax_unit("ny_standard_deduction", period)
        itemized = tax_unit("ny_itemized_deductions", period)
        method = tax_unit("state_deduction_method", period)
        elects_itemized = state_itemization_uses_itemized(method, True)
        elects_itemized = apply_partial_input(
            tax_unit, period, "ny_itemizes", elects_itemized
        )
        return elects_itemized & (itemized >= standard)


def ny_uses_itemized_deductions(tax_unit, period, parameters):
    itemizes = tax_unit("ny_itemizes", period)
    if period.start.year < 2018:
        return itemizes
    method = tax_unit("state_deduction_method", period)
    if joint_itemization_is_enabled(period, parameters):
        # A supplied native NY election can bypass the formula above.
        return itemizes & (
            tax_unit("ny_itemized_deductions", period)
            >= tax_unit("ny_standard_deduction", period)
        )
    return where(
        method == StateDeductionMethod.AUTOMATIC,
        itemizes,
        (method == StateDeductionMethod.ITEMIZED)
        & (
            tax_unit("ny_itemized_deductions", period)
            >= tax_unit("ny_standard_deduction", period)
        ),
    )
