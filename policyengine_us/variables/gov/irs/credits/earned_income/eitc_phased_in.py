from policyengine_us.model_api import *


class eitc_phased_in(Variable):
    value_type = float
    entity = TaxUnit
    label = "EITC phase-in amount"
    unit = USD
    documentation = "EITC maximum amount, taking into account earnings."
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        earnings = tax_unit("eitc_earned_income", period)
        return phase_in(tax_unit, period, earnings)


def phase_in(tax_unit, period, earnings):
    maximum = tax_unit("eitc_maximum", period)
    phase_in_rate = tax_unit("eitc_phase_in_rate", period)
    return min_(maximum, earnings * phase_in_rate)
