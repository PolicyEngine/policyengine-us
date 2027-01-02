from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._weekly_benefit_amount import (
    weekly_benefit_amount,
)


class ks_ui_weekly_benefit_amount_with_all_wages(Variable):
    documentation = """
    The weekly benefit amount worked out from all the wages in the claim's base
    period (K.S.A. 44-704(b)), before the law takes any away, with the minimum
    and maximum in force when the benefit year began.
    ks_ui_meets_requalifying_test multiplies this amount by eight.

    The claim pays ks_ui_weekly_benefit_amount, which is lower for some
    claimants who fall short of that test.
    """

    value_type = float
    entity = Person
    label = "Kansas UI weekly benefit amount with all base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        high_quarter_wages = claim_wages(person)("ks_ui_high_quarter_wages", period)
        return weekly_benefit_amount(high_quarter_wages, person, period, parameters)
