from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wages_left import read_wages_left
from policyengine_us.variables.gov.states.de.dol.unemployment_insurance._weekly_benefit_amount import (
    weekly_benefit_amount,
)


class de_ui_unreduced_weekly_benefit_amount(Variable):
    documentation = """
    The claim's weekly benefit amount before any reduction for low base-period
    wages: 1/46 of the wages paid in the two highest base-period quarters, with
    any fraction of a dollar dropped, held to the $20 minimum and the maximum
    (19 Del. C. § 3313(t)). § 3315(6)a. compares base-period wages with 36
    times this amount.

    Most claims use de_ui_high_quarter_wages and
    de_ui_second_high_quarter_wages. A claimant who falls short of
    de_ui_meets_requalifying_test loses any wages paid after the earlier base
    period and before the earlier filing (§ 3315(6)b.), so that claim uses
    de_ui_high_quarter_wages_after_removal and
    de_ui_second_high_quarter_wages_after_removal. The result is never below
    the minimum, so a claimant with no wages left still shows an amount here,
    though de_ui pays nothing.

    The maximum depends on when the benefit year begins: $330 from January 1,
    2004 (§ 3313(k)), $400 from June 30, 2019 (82 Del. Laws c. 80 as enacted;
    the codified § 3313(s) reads July 1, 2019) and $450 from April 2, 2023
    (§ 3313(t)). The model uses the one in force on the day in
    unemployment_insurance_benefit_year_start_day. de_ui says what it uses if
    no day is entered.
    """

    value_type = float
    entity = Person
    label = "Delaware UI unreduced weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
    )

    def formula(person, period, parameters):
        meets_test = person("de_ui_meets_requalifying_test", period)
        _, high_left, second_left = read_wages_left(
            claim_wages(person),
            period,
            "de_ui_base_period_wages",
            "de_ui_high_quarter_wages",
            "de_ui_second_high_quarter_wages",
        )
        high_quarter_wages = where(
            meets_test,
            claim_wages(person)("de_ui_high_quarter_wages", period),
            high_left,
        )
        second_high_quarter_wages = where(
            meets_test,
            claim_wages(person)("de_ui_second_high_quarter_wages", period),
            second_left,
        )
        return weekly_benefit_amount(
            high_quarter_wages, second_high_quarter_wages, person, period, parameters
        )
