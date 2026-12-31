from policyengine_us.model_api import *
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
    (§ 3313(t)). Annual variables read parameters on January 1, so one maximum
    applies to a whole calendar year. The model uses the one in force for most
    of its days: $400 for all of 2019 and $450 for all of 2023. de_ui says
    which claims that gets wrong.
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
        p = parameters(period).gov.states.de.dol.unemployment_insurance.wba
        meets_test = person("de_ui_meets_requalifying_test", period)
        high_quarter_wages = where(
            meets_test,
            person("de_ui_high_quarter_wages", period),
            person("de_ui_high_quarter_wages_after_removal", period),
        )
        second_high_quarter_wages = where(
            meets_test,
            person("de_ui_second_high_quarter_wages", period),
            person("de_ui_second_high_quarter_wages_after_removal", period),
        )
        return weekly_benefit_amount(high_quarter_wages, second_high_quarter_wages, p)
