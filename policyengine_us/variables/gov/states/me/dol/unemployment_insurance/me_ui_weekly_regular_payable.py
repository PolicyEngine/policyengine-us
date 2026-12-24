from policyengine_us.model_api import *


class me_ui_weekly_regular_payable(Variable):
    documentation = """
    Regular (non-dependent) part of the Maine UI weekly payable benefit.

    The model rounds this part down to whole dollars on its own and charges it
    to the maximum benefit amount. The dependents' part is the rest of the
    weekly total, which is rounded down too, so the loss from rounding the
    total falls on the dependents' part. A maximum benefit amount of 26 times
    the WBA covers 26 full regular payments, and lasts longer when weekly
    earnings reduce them.
    """

    value_type = float
    entity = Person
    label = "Maine UI weekly payable regular benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "me_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/26/title26sec1043.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.partial
        wba = person("me_ui_weekly_benefit_amount", period)
        earnings = person("me_ui_gross_weekly_earnings", period)
        # Nothing is payable in a week of excess earnings, so the cap at the
        # weekly payable benefit also zeroes the regular part.
        payable = person("me_ui_weekly_payable", period)
        reduced_wba = max_(wba - max_(earnings - p.disregard, 0), 0)
        return min_(np.floor(reduced_wba), payable)
