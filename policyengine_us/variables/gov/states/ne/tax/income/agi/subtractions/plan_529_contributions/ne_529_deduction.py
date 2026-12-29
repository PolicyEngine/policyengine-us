from policyengine_us.model_api import *


class ne_529_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Nebraska college savings, ABLE and Give to Enable contribution subtraction"
    documentation = (
        "Neb. Rev. Stat. § 77-2716(8)(b) subtraction for contributions to the "
        "Nebraska Educational Savings Plan Trust, to achieving a better life "
        "experience (ABLE) accounts under Neb. Rev. Stat. §§ 77-1401 to "
        "77-1409 and, from 2026, to the Give to Enable Support Cash Fund, "
        "limited to one cap for all of them together (Schedule I lines 22, 24 "
        "and 25). Only the head's and spouse's contributions count; a "
        "dependent's own contributions belong on the dependent's return. "
        "Nebraska allows only its own college savings plans and its own ABLE "
        "plan, but investment_in_529_plan_indv and able_contributions_person "
        "do not tell plans apart, so this subtraction counts contributions to "
        "any state's plan."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2025/f_Individual_Income_Tax_Booklet.pdf#page=25",
        # PDF pages 23-24
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_individual_income_tax_booklet.pdf#page=23",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ne.tax.income.agi.subtractions.plan_529_contributions
        # Schedule I lines 22, 24 and 25 subtract "your contributions": the
        # reduction is to the filer's own federal AGI, so a dependent's own
        # contributions are left out.
        contributions = tax_unit_non_dep_add(tax_unit, period, p.contributions)
        filing_status = tax_unit("filing_status", period)
        # § 77-2716(8)(b) caps college savings, ABLE and Give to Enable
        # contributions together. The 2026 booklet prints the same maximum
        # separately on Schedule I lines 22, 24 and 25.
        return min_(contributions, p.cap[filing_status])
