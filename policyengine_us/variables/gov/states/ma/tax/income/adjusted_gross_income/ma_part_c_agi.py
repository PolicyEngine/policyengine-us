from policyengine_us.model_api import *


class ma_part_c_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part C AGI"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.mass.gov/info-details/mass-general-laws-c62-ss-2",
        "https://taxsim.nber.org/historical_state_tax_forms/MA/2024/dor-2024-inc-sch-b-(form-1).pdf#page=2",
        "https://taxsim.nber.org/historical_state_tax_forms/MA/2023/dor-2023-inc-sch-d-(form-1).pdf",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # Part B gross income starts from irs_gross_income, which leaves out
        # tax unit dependents, whose interest, dividends and gains are on their
        # own returns, so Parts A and C count only the head's and spouse's.
        # Schedule B applies a Part A net loss first against up to $2,000
        # of dividends (line 20). Only the rest (line 21) offsets Part C
        # gains (line 22 and Schedule D, lines 14 and 15).
        part_a_net_gain = tax_unit("ma_part_a_net_capital_gains", period)
        part_a_loss = max_(0, -part_a_net_gain)
        loss_against_dividends = tax_unit(
            "ma_short_term_loss_against_dividends", period
        )
        remaining_part_a_loss = part_a_loss - loss_against_dividends
        # Massachusetts Schedule D, line 13 excludes collectible gains.
        long_term_capital_gains = tax_unit("ma_long_term_capital_gains", period)
        return max_(0, long_term_capital_gains - remaining_part_a_loss)
