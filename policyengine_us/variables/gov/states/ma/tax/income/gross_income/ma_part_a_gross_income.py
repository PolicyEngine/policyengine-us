from policyengine_us.model_api import *


class ma_part_a_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part A gross income"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/info-details/mass-general-laws-c62-ss-2"
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # Part B gross income starts from irs_gross_income, which leaves out
        # tax unit dependents, whose interest, dividends and gains are on their
        # own returns, so Parts A and C count only the head's and spouse's.
        dividends = tax_unit_non_dep_add(tax_unit, period, ["dividend_income"])
        nonnegative_short_term_capital_gains = max_(
            0, tax_unit_non_dep_add(tax_unit, period, ["short_term_capital_gains"])
        )
        collectibles = tax_unit("ma_long_term_collectible_gains", period)
        # M.G.L. c. 62, § 2(b)(1) includes long-term collectible gains in Part A.
        return dividends + nonnegative_short_term_capital_gains + collectibles
