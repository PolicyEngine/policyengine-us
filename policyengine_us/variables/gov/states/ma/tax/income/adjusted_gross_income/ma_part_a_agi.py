from policyengine_us.model_api import *


class ma_part_a_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part A AGI"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/info-details/mass-general-laws-c62-ss-2"  # (c)
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # Part B gross income starts from irs_gross_income, which leaves out
        # tax unit dependents, whose interest, dividends and gains are on their
        # own returns, so Parts A and C count only the head's and spouse's.
        part_a_gross_income = tax_unit("ma_part_a_gross_income", period)
        short_term_capital_gains = tax_unit_non_dep_add(
            tax_unit, period, ["short_term_capital_gains"]
        )
        collectibles = tax_unit("ma_long_term_collectible_gains", period)
        part_a_net_gain = tax_unit("ma_part_a_net_capital_gains", period)
        long_term_capital_gains = tax_unit("ma_long_term_capital_gains", period)
        # Schedule B, lines 19c and 25. Part A losses first reduce
        # collectibles, and net Part C losses also reduce Part A gains.
        short_term_loss_against_collectibles = min_(
            max_(0, -short_term_capital_gains), collectibles
        )
        part_c_loss_against_part_a_gains = min_(
            max_(0, -long_term_capital_gains),
            max_(0, part_a_net_gain),
        )
        # Schedule B, lines 20 and 32.
        losses_against_dividends = add(
            tax_unit,
            period,
            [
                "ma_short_term_loss_against_dividends",
                "ma_long_term_loss_against_dividends",
            ],
        )

        collectibles_deduction = tax_unit("ma_long_term_collectibles_deduction", period)
        deductions = (
            losses_against_dividends
            + short_term_loss_against_collectibles
            + part_c_loss_against_part_a_gains
            + collectibles_deduction
        )
        return max_(0, part_a_gross_income - deductions)
