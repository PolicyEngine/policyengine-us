from policyengine_us.model_api import *


class vt_capital_gains_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont capital gains exclusion"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = (
        # PDF pages 1-2
        "https://tax.vermont.gov/sites/tax/files/documents/IN-153-2024.pdf#page=1",
        "https://legislature.vermont.gov/statutes/section/32/151/05811",
    )

    def formula(tax_unit, period, parameters):
        # Get adjusted net capital gains (used for flat exclusion). Like the
        # federal amount, the qualified dividends taken out of it are the head
        # and spouse's; a tax unit dependent's are on the dependent's own return.
        adjusted_net_capital_gain = tax_unit("adjusted_net_capital_gain", period)
        # From 2026, the gain and taxable income used for this exclusion
        # include the section 1202 addition under 32 V.S.A. 5811(21)(B)(ii)(II).
        section_1202_addition = tax_unit("vt_section_1202_addition", period)
        qualified_dividends = tax_unit_non_dep_add(
            tax_unit, period, ["qualified_dividend_income"]
        )
        reduced_adjusted_net_capital_gain = max_(
            adjusted_net_capital_gain - qualified_dividends + section_1202_addition,
            0,
        )
        p = parameters(period).gov.states.vt.tax.income.agi.exclusions.capital_gain

        # The flat exclusion includes gains on financial instruments.
        flat_exclusion = min_(reduced_adjusted_net_capital_gain, p.flat.cap)

        # The percentage exclusion applies only to eligible assets.
        percentage_exclusion = tax_unit("vt_percentage_capital_gains_exclusion", period)

        # Filer chooses the larger exclusion
        chosen_exclusion = max_(flat_exclusion, percentage_exclusion)

        # The chosen exclusion cannot exceed 40% of the statutory income base.
        federal_taxable_income = tax_unit("taxable_income", period)
        cap = (federal_taxable_income + section_1202_addition) * p.income_share_cap
        return min_(chosen_exclusion, cap)
