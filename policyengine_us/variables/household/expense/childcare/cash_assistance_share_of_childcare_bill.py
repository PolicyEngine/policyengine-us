from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare._childcare_bill_share import (
    childcare_bill_share,
)


class cash_assistance_share_of_childcare_bill(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Share of the child care bill for a dependent child or an incapacitated person"
    )
    unit = "/1"
    quantity_type = STOCK
    definition_period = YEAR
    documentation = (
        "The part of childcare_expenses that a state cash assistance deduction "
        "for the care of a dependent child or an incapacitated adult covers, "
        "weighted by each member's pre-subsidy charge. A dependent child is "
        "under 18, or 18 and in secondary school. The share is below 1 only "
        "where the bill pays for an 18-year-old who has left school, can care "
        "for themselves and is under court supervision."
    )
    reference = (
        # Minor child: under 18, or under 19 and a full-time secondary student.
        "https://www.law.cornell.edu/uscode/text/42/619",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        covered = person("is_child_or_incapacitated", period) | person(
            "is_in_secondary_school", period
        )
        return childcare_bill_share(spm_unit, period, covered)
