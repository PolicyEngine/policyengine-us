from policyengine_us.model_api import *


class ne_income_tax_before_refundable_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "NE income tax before refundable credits"
    unit = USD
    definition_period = YEAR
    reference = (
        # Neb. Rev. Stat. 77-2715(1) limits Nebraska tax after nonrefundable
        # credits to federal tax before credits for an individual whose
        # additions under 77-2716 are below $5,000.
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2715",
        # 2026 booklet, line 35 and the Federal Tax Liability Worksheet
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_individual_income_tax_booklet.pdf#page=15",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        itax_before_credits = tax_unit("ne_income_tax_before_credits", period)
        nonrefundable_credits = tax_unit("ne_non_refundable_credits", period)
        ne_amount = max_(0, itax_before_credits - nonrefundable_credits)
        # 77-2715(1) tests additions alone. Line 1 of the booklet's Federal
        # Tax Liability Worksheet tests additions minus subtractions; the
        # model follows the statute (register candidate
        # us-ne:federal-tax-liability-limit-net-adjustments).
        ne_additions = tax_unit("ne_additions", period)
        p = parameters(period).gov.states.ne.tax.income
        adjustment = ne_additions < p.credits.nonrefundable_adjust_limit
        us_amt = tax_unit("income_tax_before_credits", period)
        us_amount = where(adjustment, us_amt, ne_amount)
        return min_(ne_amount, us_amount)
