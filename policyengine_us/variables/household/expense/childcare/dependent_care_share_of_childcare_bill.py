from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare._childcare_bill_share import (
    childcare_bill_share,
)


class dependent_care_share_of_childcare_bill(Variable):
    value_type = float
    entity = SPMUnit
    label = "Share of the child care bill for a child or an incapacitated person"
    unit = "/1"
    quantity_type = STOCK
    definition_period = YEAR
    documentation = (
        "The part of childcare_expenses that a deduction for the care of a "
        "child or an incapacitated person covers, weighted by each member's "
        "pre-subsidy charge. It is below 1 only where the bill pays for an "
        "18-year-old who is under court supervision and can care for "
        "themselves, or where a charge entered for a member pays for someone "
        "else of that kind."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(4)"

    def formula(spm_unit, period, parameters):
        covered = spm_unit.members("is_child_or_incapacitated", period)
        return childcare_bill_share(spm_unit, period, covered)
