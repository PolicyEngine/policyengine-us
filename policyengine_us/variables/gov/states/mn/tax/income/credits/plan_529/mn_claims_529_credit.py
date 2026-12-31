from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.tax.income.credits.plan_529.mn_529_contribution_credit import (
    credit_limit,
)


class mn_claims_529_credit(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Claims the Minnesota 529 credit instead of the subtraction"
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0684#stat.290.0684.2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1529-26.pdf#page=2",
        "https://www.revenue.state.mn.us/sites/default/files/2018-11/m1529_18.pdf#page=2",
    )
    defined_for = StateCode.MN

    def formula_2017(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.plan_529
        # Subd. 2(a): no credit for somebody "eligible to be claimed as a
        # dependent". Whoever is claimed is eligible, also where an entry of
        # claimable_as_dependent_on_another_return for somebody else hides it.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        claimed = person("claimed_as_dependent_on_another_return", period)
        dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere", period
        ) | tax_unit.any(filer & claimed)
        choice = tax_unit("mn_529_benefit_choice", period)
        agi = tax_unit("adjusted_gross_income", period)
        # Follow Schedule M1529's guidance when the filer gives no choice.
        default_credit = (agi > 0) & (agi <= p.reduction_start)
        # The 2018 schedule: above the income limit "you are not eligible for the
        # credit. However, you may be eligible for the subtraction."
        some_credit = credit_limit(tax_unit, period, parameters) >= 0.005
        elected = (choice == choice.possible_values.CREDIT) & some_credit
        unspecified = choice == choice.possible_values.NOT_STATED
        return ~dependent & (elected | (unspecified & default_credit))
