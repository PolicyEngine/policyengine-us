from policyengine_us.model_api import *


class or_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Oregon UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html",
        "https://unemployment.oregon.gov/uploads/docs/UIPUB350-EN.pdf#page=14",
    )

    def formula(person, period, parameters):
        p = getattr(parameters(period).gov.states, "or").oed.unemployment_insurance.mba
        wba = person("or_ui_weekly_benefit_amount", period)
        bpw = max_(person("or_ui_base_period_wages", period), 0)
        return np.floor(min_(p.max_weeks * wba, p.base_period_wages_share * bpw))
