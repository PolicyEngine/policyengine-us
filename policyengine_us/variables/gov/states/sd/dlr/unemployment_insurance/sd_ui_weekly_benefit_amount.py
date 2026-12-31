from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._wages_used import (
    wages_used,
)
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._weekly_benefit_amount import (
    weekly_benefit_amount,
)


class sd_ui_weekly_benefit_amount(Variable):
    documentation = """
    What the claim pays for a full week: 1/26 of the wages in the highest
    quarter, with any fraction of a dollar dropped, up to the maximum (SDCL
    § 61-6-2). The maximum is the one in force on the day in
    unemployment_insurance_benefit_year_start_day, or on January 1 if no day
    is entered (§ 61-1-1(19)). sd_ui says what to enter.

    Most claims use sd_ui_high_quarter_wages. A claimant who falls short of
    sd_ui_meets_requalifying_test can lose wages (§ 61-6-36), so that claim
    uses sd_ui_high_quarter_wages_after_removal.

    The result is never below $28, which is what a highest quarter of $728, the
    lowest that qualifies (§ 61-6-4), gives. So a claimant with no wages left
    still shows $28 here, though sd_ui pays nothing.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-2.html",
        "https://sdlegislature.gov/api/Statutes/61-6-4.html",
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
    )

    def formula(person, period, parameters):
        high_quarter_wages = wages_used(person, period, "sd_ui_high_quarter_wages")
        return weekly_benefit_amount(high_quarter_wages, person, period, parameters)
