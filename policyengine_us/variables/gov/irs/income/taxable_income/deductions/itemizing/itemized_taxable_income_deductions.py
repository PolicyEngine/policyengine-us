from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions_reduction import (
    itemized_input_mask,
    itemized_total,
    section_68_reduction_given_itemized_deductions,
)


def itemized_amounts(tax_unit, period, parameters):
    """Keep Core's reduction, including reform values and explicit zeroes."""
    name = "itemized_taxable_income_deductions_reduction"
    reduction = tax_unit(name, period)
    p = parameters(period).gov.irs.deductions.itemized.limitation
    if not (p.applies and p.obbb.applies):
        return tax_unit("total_itemized_taxable_income_deductions", period), reduction
    total = itemized_total(tax_unit, period, parameters)
    entered = itemized_input_mask(tax_unit, period, name)
    if entered.any() and not entered.all():
        calculated = section_68_reduction_given_itemized_deductions(
            tax_unit, period, parameters, total
        )
        reduction = where(entered, reduction, calculated)
    return total, reduction


class itemized_taxable_income_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Itemized taxable income deductions"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        total_deductions, reduction = itemized_amounts(tax_unit, period, parameters)
        return max_(0, total_deductions - reduction)
