from policyengine_us.model_api import *


class eitc_reduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "EITC reduction"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s32/#a-2"

    def formula(tax_unit, period, parameters):
        earnings = tax_unit("eitc_earned_income", period)
        return phase_out(tax_unit, period, earnings)


def phase_out(tax_unit, period, earnings):
    agi = tax_unit("adjusted_gross_income", period)
    phase_out_start = tax_unit("eitc_phase_out_start", period)
    phase_out_rate = tax_unit("eitc_phase_out_rate", period)
    return phase_out_rate * max_(0, max_(earnings, agi) - phase_out_start)
