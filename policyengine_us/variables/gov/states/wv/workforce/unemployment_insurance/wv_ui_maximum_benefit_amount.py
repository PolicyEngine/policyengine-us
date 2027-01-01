from policyengine_us.model_api import *


class wv_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "West Virginia UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=10",
        "https://code.wvlegislature.gov/21A-6-13/",
    )

    def formula(person, period, parameters):
        # §21A-6-10(b): the maximum benefit for each wage class is 26 times
        # the weekly benefit rate (column (D)); §21A-6-13 caps total benefits
        # in a benefit year at that amount.
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance.mba
        weekly_benefit_amount = person("wv_ui_weekly_benefit_amount", period)
        return weekly_benefit_amount * p.wba_multiplier
