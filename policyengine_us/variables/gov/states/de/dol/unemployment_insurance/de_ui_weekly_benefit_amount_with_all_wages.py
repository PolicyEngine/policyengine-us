from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.de.dol.unemployment_insurance._weekly_benefit_amount import (
    weekly_benefit_amount,
)


class de_ui_weekly_benefit_amount_with_all_wages(Variable):
    documentation = """
    The weekly benefit amount worked out from all the wages in the claim's base
    period (19 Del. C. § 3313(t)), before the law takes any away.
    de_ui_meets_requalifying_test multiplies this amount by 10.

    The claim pays de_ui_weekly_benefit_amount, which is lower for some
    claimants who fall short of that test. This amount also comes before the
    § 3315(6)a. reduction for low base-period wages. That makes no difference
    to a claimant who can be paid, because wages of $720 or more never bring
    a reduction.
    """

    value_type = float
    entity = Person
    label = "Delaware UI weekly benefit amount with all base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = "https://delcode.delaware.gov/title19/c033/sc02/index.html"

    def formula(person, period, parameters):
        return weekly_benefit_amount(
            claim_wages(person)("de_ui_high_quarter_wages", period),
            claim_wages(person)("de_ui_second_high_quarter_wages", period),
            person,
            period,
            parameters,
        )
