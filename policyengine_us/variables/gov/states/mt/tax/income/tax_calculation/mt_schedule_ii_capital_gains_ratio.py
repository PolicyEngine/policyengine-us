from policyengine_us.model_api import *


class mt_schedule_ii_capital_gains_ratio(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana source net long-term capital gains ratio on Form 2 Schedule II"
    unit = "/1"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "From 2024, enter Montana source net long-term capital gains divided "
        "by all net long-term capital gains, from 0 to 1 (Schedule II lines "
        "21 to 25 in 2024 and 20 to 24 in 2025). Values above 1 count as 1. "
        "A negative or missing entry applies the full capital gains tax."
    )
    reference = "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=30"

    def formula(tax_unit, period, parameters):
        return tax_unit.filled_array(-1)
