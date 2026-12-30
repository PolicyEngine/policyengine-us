from policyengine_us.model_api import *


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
        # Schedule M1529, line 1 counts only what the filer and spouse paid.
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        payments = person("investment_in_529_plan_indv", period)
        invested = invested - tax_unit.sum(payments * dependent)
        withdrawn = tax_unit("withdrawals_from_529_plans", period)
        contributions = max_(0, invested - withdrawn)
        agi = tax_unit("adjusted_gross_income", period)
        status = tax_unit("filing_status", period)
        joint = status == status.possible_values.JOINT
        rate = p.reduction_rate[status]
        maximum = p.maximum - rate * max_(0, agi - p.reduction_start)
        # Candidate: us-mn:529-joint-reduction-floor
        # Subd. 2(d) stops the first reduction at the floor even in 2018.
        second = rate * max_(0, agi - p.second_reduction_start)
        joint_maximum = max_(p.joint_minimum, maximum) - second
        limit = max_(0, where(joint, joint_maximum, maximum))
        return claims * min_(p.rate * contributions, limit)
