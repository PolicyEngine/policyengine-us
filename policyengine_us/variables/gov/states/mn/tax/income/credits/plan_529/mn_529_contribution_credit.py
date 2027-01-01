from policyengine_us.model_api import *


def credit_limit(tax_unit, period, parameters):
    """The largest credit that the return's income leaves."""
    p = parameters(period).gov.states.mn.tax.income.credits.plan_529
    agi = tax_unit("adjusted_gross_income", period)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    rate = p.reduction_rate[status]
    maximum = p.maximum - rate * max_(0, agi - p.reduction_start)
    # Through 2018 subd. 2(d)(1) reduces up to an income of its own, and only
    # above it is the maximum $250. Since 2019 the reduction stops at $250.
    floored = max_(p.joint_minimum, maximum)
    first = where(agi > p.joint_floor_start, floored, maximum)
    second = rate * max_(0, agi - p.second_reduction_start)
    return max_(0, where(joint, first - second, maximum))


class mn_529_contribution_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota 529 contribution credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0684#stat.290.0684.2"
    defined_for = StateCode.MN

    def formula_2017(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.plan_529
        claims = tax_unit("mn_claims_529_credit", period)
        # Subd. 1(b)(1): contributions count less the year's withdrawals.
        invested = tax_unit("investment_in_529_plan", period)
        withdrawn = tax_unit("withdrawals_from_529_plans", period)
        contributions = max_(0, invested - withdrawn)
        limit = credit_limit(tax_unit, period, parameters)
        return claims * min_(p.rate * contributions, limit)
