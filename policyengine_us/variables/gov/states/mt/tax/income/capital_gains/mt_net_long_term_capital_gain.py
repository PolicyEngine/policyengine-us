from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class mt_net_long_term_capital_gain(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana net long-term capital gain for preferential rates"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=17"

    def formula(tax_unit, period):
        lines = filer_schedule_d_lines(tax_unit, period)
        return max_(0, min_(lines.line_15, lines.line_16))
