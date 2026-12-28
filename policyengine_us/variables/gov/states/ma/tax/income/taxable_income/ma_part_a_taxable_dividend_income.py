from policyengine_us.model_api import *


class ma_part_a_taxable_dividend_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part A taxable income from dividends"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.mass.gov/service-details/view-massachusetts-personal-income-tax-exemptions",
        "https://www.mass.gov/doc/2025-schedule-b-interest-dividends-and-certain-capital-gains-and-losses/download#page=2",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # Schedule B, line 33: dividends after the capital losses applied.
        dividends = tax_unit("ma_part_a_adjusted_dividends", period)
        part_b_excess_exemption = tax_unit("ma_part_b_excess_exemption", period)
        collectibles = tax_unit("ma_long_term_collectible_gains_after_losses", period)
        part_a_agi = tax_unit("ma_part_a_agi", period)
        # For the collectible gain split, Schedule B line 38 caps taxable
        # dividends at the amount left after the line 36 exemption.
        taxable_part_a = max_(0, part_a_agi - part_b_excess_exemption)
        return where(
            collectibles > 0,
            min_(dividends, taxable_part_a),
            max_(0, dividends - part_b_excess_exemption),
        )
