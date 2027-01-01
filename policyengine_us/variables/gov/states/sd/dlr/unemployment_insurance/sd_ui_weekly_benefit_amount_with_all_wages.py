from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._wages_used import (
    claim_wages,
)
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._weekly_benefit_amount import (
    weekly_benefit_amount,
)


class sd_ui_weekly_benefit_amount_with_all_wages(Variable):
    documentation = """
    The weekly benefit amount worked out from all the wages in the claim's base
    period (SDCL § 61-6-2), before the law takes any away. Its maximum is the
    one that sd_ui_weekly_benefit_amount uses.
    sd_ui_meets_requalifying_test multiplies this amount by four.

    The claim pays sd_ui_weekly_benefit_amount, which is lower for some
    claimants who fall short of that test.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI weekly benefit amount with all base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Statutes/61-6-2.html"

    def formula(person, period, parameters):
        return weekly_benefit_amount(
            claim_wages(person)("sd_ui_high_quarter_wages", period),
            person,
            period,
            parameters,
        )
