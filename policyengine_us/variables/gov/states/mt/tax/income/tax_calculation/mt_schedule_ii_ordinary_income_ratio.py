from policyengine_us.model_api import *


class mt_schedule_ii_ordinary_income_ratio(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana source ordinary income ratio on Form 2 Schedule II"
    unit = "/1"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Enter the Montana source ordinary income ratio from Form 2, Schedule "
        "II (line 18 in 2025), from 0 to 1. Values above 1 count as 1. From "
        "2024 this applies only to ordinary income tax. A negative or missing "
        "entry uses resident military receipts and assumes all other ordinary "
        "income is from Montana."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0040/0150-0300-0210-0040.html",  # (1)(a)
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=19",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=29",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit.filled_array(-1)
