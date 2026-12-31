from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.tax.income.credits.plan_529.mn_529_contribution_credit import (
    maximum_529_credit,
)


class mn_claims_529_credit(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Claims the Minnesota 529 credit instead of the subtraction"
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0684#stat.290.0684.2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1529-26.pdf#page=2",
    )
    defined_for = StateCode.MN

    def formula_2017(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.plan_529
        dependent = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        choice = tax_unit("mn_529_benefit_choice", period)
        agi = tax_unit("adjusted_gross_income", period)
        # Follow Schedule M1529's guidance when the filer gives no choice.
        default_credit = (agi > 0) & (agi <= p.reduction_start)
        # A filer whose income leaves no credit may still take the subtraction.
        eligible = maximum_529_credit(tax_unit, period, parameters) > 0.005
        elected = eligible & (choice == choice.possible_values.CREDIT)
        unspecified = choice == choice.possible_values.NOT_STATED
        return ~dependent & (elected | (unspecified & default_credit))
