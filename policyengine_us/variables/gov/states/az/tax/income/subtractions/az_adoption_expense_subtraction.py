from policyengine_us.model_api import *


class az_adoption_expense_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona adoption expense subtraction"
    unit = USD
    reference = (
        # A.R.S. 43-1022(12): unreimbursed costs, subtracted only in the year
        # of the final adoption order
        "https://www.azleg.gov/ars/43/01022.htm",
        # Laws 2023, chapter 147, section 2: the 2023 through 2025 amount
        "https://www.azleg.gov/legtext/56leg/1R/laws/0147.pdf#page=3",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.subtractions.adoption

        filing_status = tax_unit("az_filing_status", period)
        person = tax_unit.members
        # Only the family's own costs count. Employer adoption assistance is
        # already out of federal adjusted gross income (26 USC 137).
        expenses = person("unreimbursed_adoption_expenses", period)
        # The subtraction is allowed only in the year of the final order.
        adopted_this_year = person("adopted_this_year", period)
        total_expenses = tax_unit.sum(expenses * adopted_this_year)

        max_amount = p.max_amount[filing_status]

        return min_(total_expenses, max_amount)
