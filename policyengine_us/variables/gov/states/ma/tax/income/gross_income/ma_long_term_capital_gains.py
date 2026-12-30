from policyengine_us.model_api import *


class ma_long_term_capital_gains(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part C long-term capital gains and losses"
    documentation = (
        "Long-term amounts on Massachusetts Schedule D: long-term capital "
        "gains and losses minus gains on collectibles, capital gain distributions "
        "reported without a federal Schedule D (line 6) and Form 4797, Part II gains and losses "
        "(line 7). PolicyEngine has a single Form 4797 input, so it also "
        "counts any gain or loss on business property held one year or less, "
        "which belongs on Schedule B, lines 12 and 17. Only the head's and "
        "spouse's amounts count."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.mass.gov/doc/2025-schedule-d-long-term-capital-gains-and-losses-excluding-collectibles-and-pre-1996-installment-sales/download#page=1",
        "https://taxsim.nber.org/historical_state_tax_forms/MA/2023/dor-2023-inc-form1-instructions.pdf#page=27",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # A dependent's gains are on the dependent's own return, as
        # irs_gross_income leaves them out of the filers' federal AGI.
        long_term = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["long_term_capital_gains", "non_sch_d_capital_gains", "other_net_gain"],
        )
        # Schedule D line 13 subtracts line 12, the gain transferred to Part A.
        return long_term - tax_unit("ma_long_term_collectible_gains", period)
