from policyengine_us.model_api import *


class dependent_care_share_of_childcare_bill(Variable):
    value_type = float
    entity = SPMUnit
    label = "Share of the child care bill for a child or an incapacitated person"
    unit = "/1"
    quantity_type = STOCK
    definition_period = YEAR
    documentation = (
        "The part of childcare_expenses that a deduction for the care of a "
        "child or an incapacitated person covers. It is below 1 only where "
        "the bill pays for an 18-year-old who is under court supervision and "
        "can care for themselves."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(4)"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        shares_bill = person("shares_childcare_bill", period)
        covered = person("is_child_or_incapacitated", period)
        sharers = spm_unit.sum(shares_bill)
        return np.divide(
            spm_unit.sum(shares_bill & covered),
            sharers,
            out=np.ones_like(sharers, dtype=float),
            where=sharers > 0,
        )
