from policyengine_us.model_api import *


class me_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Maine UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "me_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/26/title26sec1043.html",
        "https://www.maine.gov/unemployment/claimsfaq/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.partial
        allowance = person("me_ui_dependent_allowance", period)
        return weekly_with_allowance(person, period, p, allowance)


def weekly_with_allowance(person, period, p, allowance):
    wba = person("me_ui_weekly_benefit_amount", period)
    earnings = person("me_ui_gross_weekly_earnings", period)
    reduced_wba = max_(wba - max_(earnings - p.disregard, 0), 0)
    # A week with earnings at or above the WBA plus the excess earnings
    # cap is not a week of partial unemployment, so nothing is payable,
    # including the dependents' allowance.
    excess_earnings = earnings >= wba + p.excess_earnings_cap
    return where(excess_earnings, 0, np.floor(reduced_wba + allowance))
