from policyengine_us.model_api import *


class mn_529_contribution_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota 529 Plan Contribution Subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.23",
        "https://www.revenue.state.mn.us/education-savings-account-contribution-subtraction",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.subtractions.education_savings
        # 290.0684, subd. 1(b)(1): contributions count less the year's withdrawals.
        invested = tax_unit("investment_in_529_plan", period)
        # Schedule M1529, line 1 counts only what the filer and spouse paid.
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        payments = person("investment_in_529_plan_indv", period)
        invested = invested - tax_unit.sum(payments * dependent)
        withdrawn = tax_unit("withdrawals_from_529_plans", period)
        contributions = max_(0, invested - withdrawn)
        # Get filing status for maximum limit
        filing_status = tax_unit("filing_status", period)
        max_subtraction = p.cap[filing_status]
        # Subtraction is lesser of contributions or maximum
        claims_credit = tax_unit("mn_claims_529_credit", period)
        return where(claims_credit, 0, min_(contributions, max_subtraction))
