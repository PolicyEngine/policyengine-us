from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.tax.income.deductions.dc_deduction_joint import (
    dc_itemizes,
)
from policyengine_us.variables.gov.states.dc.tax.income.deductions.dc_itemized_deductions import (
    itemized_deductions_at_agi,
)


class dc_deduction_separate(Variable):
    value_type = float
    entity = TaxUnit
    label = "DC deduction when spouses file separately on the same return"
    unit = USD
    documentation = (
        "The couple's DC deduction to divide when they file separately on the "
        "same DC return. It is the joint deduction, except that the itemized "
        "phase-out counts the income that the Form D-2440 exclusion takes "
        "only on a joint return."
    )
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.03"

    def formula(tax_unit, period, parameters):
        dc_agi = add(tax_unit, period, ["dc_agi"])
        added_income = add(
            tax_unit, period, ["dc_separate_disability_exclusion_adjustment"]
        )
        extra_phase_out = dc_itemizes(tax_unit, period) * (
            itemized_deductions_at_agi(tax_unit, period, parameters, dc_agi)
            - itemized_deductions_at_agi(
                tax_unit, period, parameters, dc_agi + added_income
            )
        )
        return max_(0, tax_unit("dc_deduction_joint", period) - extra_phase_out)
