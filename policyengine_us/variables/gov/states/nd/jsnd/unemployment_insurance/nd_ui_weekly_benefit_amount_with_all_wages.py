from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.nd.jsnd.unemployment_insurance._unbounded_weekly_amount import (
    nd_ui_bounded_weekly_amount,
)


class nd_ui_weekly_benefit_amount_with_all_wages(Variable):
    documentation = """
    The weekly benefit amount worked out from all the wages in the claim's base
    period (N.D.C.C. § 52-06-04(1)(b)), before the law takes any away. Its
    maximum is the one that nd_ui_weekly_benefit_amount uses.
    nd_ui_meets_requalifying_test multiplies this amount by ten. The claim pays
    nd_ui_weekly_benefit_amount, which can be lower for a claimant who falls
    short of that test.
    """

    value_type = float
    entity = Person
    label = "North Dakota UI weekly benefit amount with all base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = "https://ndlegis.gov/cencode/t52c06.pdf#page=7"

    def formula(person, period, parameters):
        return nd_ui_bounded_weekly_amount(
            claim_wages(person)("nd_ui_high_quarter_wages", period),
            claim_wages(person)("nd_ui_second_high_quarter_wages", period),
            claim_wages(person)("nd_ui_third_high_quarter_wages", period),
            person,
            period,
            parameters,
        )
