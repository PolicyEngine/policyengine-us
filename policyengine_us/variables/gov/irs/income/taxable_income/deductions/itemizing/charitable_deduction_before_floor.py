from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


class charitable_deduction_before_floor(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction before the federal floor"
    unit = USD
    documentation = "Charitable contributions after federal percentage ceilings and before the federal contribution-base floor."
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/170"

    def formula(tax_unit, period, parameters):
        positive_agi = tax_unit("positive_agi", period)
        return charitable_deduction_before_floor_given_contribution_base(
            tax_unit,
            period,
            parameters,
            positive_agi,
            eligible_members=charitable_deduction_eligible_members(
                tax_unit, period, require_eligible_head=True
            ),
        )
