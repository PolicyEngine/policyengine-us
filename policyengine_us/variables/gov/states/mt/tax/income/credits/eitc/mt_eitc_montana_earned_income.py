from policyengine_us.model_api import *


class mt_eitc_montana_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Earned income in Montana while a resident for the state EITC"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "From 2024, part-year residents enter income earned in Montana while "
        "they were residents. Include active-duty pay earned there during "
        "that time, even if Montana exempts it from tax. MCA 15-30-2318(3) "
        "excludes only section 501(d) dividends from the credit. Leave those "
        "dividends out of this amount. Zero is valid. A negative or missing "
        "entry leaves the automatic credit calculation in place."
    )
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0180/0150-0300-0230-0180.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=14",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit.filled_array(-1)
