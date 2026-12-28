from policyengine_us.model_api import *


class or_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Oregon UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html",
        "https://secure.sos.state.or.us/oard/displayDivisionRules.action?selectedDivision=2337",
        "https://unemployment.oregon.gov/questions",
    )

    def formula(person, period, parameters):
        p = getattr(
            parameters(period).gov.states, "or"
        ).oed.unemployment_insurance.partial
        wba = person("or_ui_weekly_benefit_amount", period)
        earnings = person("or_ui_gross_weekly_earnings", period)
        disregard = max_(p.minimum_wage_multiplier * p.minimum_wage, wba * p.wba_share)
        reduced = max_(wba - max_(earnings - disregard, 0), 0)
        # ORS 657.100(1) excludes weeks with remuneration at least equal to WBA;
        # ORS 657.152 rounds any weekly payment down to a whole dollar.
        return where(earnings < wba, np.floor(reduced), 0)
