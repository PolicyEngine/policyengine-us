from policyengine_us.model_api import *


class medicare_part_b_premium(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part B premium"
    unit = USD
    definition_period = YEAR
    defined_for = "medicare_part_b_enrolled"
    reference = (
        "https://www.medicare.gov/basics/costs/medicare-costs#partB",
        "https://www.ssa.gov/OP_Home/ssact/title18/1843.htm",
    )
    documentation = (
        "Annual Medicare Part B premium paid out of pocket by a Part B "
        "enrollee, net of the standard premium a state pays through a "
        "Medicare Savings Program or a Medicaid buy-in for SSI recipients. "
        "Never below zero or above the gross premium."
    )

    def formula(person, period, parameters):
        gross_premium = person("gross_medicare_part_b_premium", period)
        # A month covered by both pathways pays the standard premium once.
        state_paid = 0
        for month in period.get_subperiods(MONTH):
            state_paid = state_paid + max_(
                person("msp_part_b_premium_coverage", month),
                person("medicaid_part_b_buy_in_premium_coverage", month),
            )
        return max_(gross_premium - state_paid, 0)
