from policyengine_us.model_api import *


class ne_income_tax_before_refundable_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "NE income tax before refundable credits"
    unit = USD
    definition_period = YEAR
    reference = (
        # Neb. Rev. Stat. 77-2715(1) limits Nebraska tax after nonrefundable
        # credits to federal tax before credits. The code applies the limit
        # when additions minus subtractions are below $5,000, as line 1 of the
        # booklet's Federal Tax Liability Worksheet does.
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2715",
        # 2026 booklet, line 35 and the Federal Tax Liability Worksheet
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_individual_income_tax_booklet.pdf#page=15",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        itax_before_credits = tax_unit("ne_income_tax_before_credits", period)
        nonrefundable_credits = tax_unit("ne_non_refundable_credits", period)
        ne_amount = max_(0, itax_before_credits - nonrefundable_credits)
        # remaining calculations follow the Federal Tax Liability Worksheet
        ne_additions = tax_unit("ne_additions", period)
        ne_subtractions = tax_unit("ne_subtractions", period)
        add_less_sub = ne_additions - ne_subtractions
        p = parameters(period).gov.states.ne.tax.income
        adjustment = add_less_sub < p.credits.nonrefundable_adjust_limit
        us_amt = tax_unit("income_tax_before_credits", period)
        us_amount = where(adjustment, us_amt, ne_amount)
        return min_(ne_amount, us_amount)
