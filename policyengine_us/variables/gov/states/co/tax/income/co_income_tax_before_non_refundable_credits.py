from policyengine_us.model_api import *


class co_income_tax_before_non_refundable_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado income tax before non-refundable credits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=387",
        # C.R.S. 39-22-104 (1.8), added by Initiative 195 (Amendment 87).
        "https://www.sos.state.co.us/pubs/elections/Initiatives/titleBoard/filings/2025-2026/195Final.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        income = tax_unit("co_taxable_income", period)
        rate = parameters(period).gov.states.co.tax.income.rate
        return income * rate

    def formula_2027(tax_unit, period, parameters):
        income = tax_unit("co_taxable_income", period)
        p = parameters(period).gov.states.co.tax.income
        gains = tax_unit.members("capital_gains_on_principal_residence", period)
        home_gain = tax_unit.sum(max_(gains, 0))
        # Losses on other assets reduce the gain included in taxable income.
        net_gain = max_(tax_unit("net_capital_gains", period), 0)
        taxable_home_gain = min_(home_gain, min_(net_gain, income))
        return (
            p.graduated_rate.calc(income - taxable_home_gain)
            + taxable_home_gain * p.principal_residence_gain_rate
        )
