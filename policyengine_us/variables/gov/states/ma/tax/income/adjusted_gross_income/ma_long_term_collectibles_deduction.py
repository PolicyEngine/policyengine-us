from policyengine_us.model_api import *


class ma_long_term_collectibles_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA deduction for long-term gains on collectibles"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section2",
        "https://www.mass.gov/doc/2025-form-1-instructions/download#page=26",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        collectibles = tax_unit("ma_long_term_collectible_gains_after_losses", period)
        share = parameters(
            period
        ).gov.states.ma.tax.income.capital_gains.long_term_collectibles_deduction
        return share * collectibles
