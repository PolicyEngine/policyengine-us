from policyengine_us.model_api import *


class me_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Maine Unemployment Insurance"
    documentation = """
    Whether a claimant meets both wage tests of 26 M.R.S. § 1192-A(2)(F): the
    base-period minimums and, if paid benefits in an earlier benefit year, the
    test of pay earned in covered work since that year began
    (me_ui_meets_requalifying_test).
    """
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1192-A.html",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.eligibility
        high = person("me_ui_high_quarter_wages", period)
        second = person("me_ui_second_high_quarter_wages", period)
        total = person("me_ui_base_period_wages", period)
        # High and second-high quarters at or above the threshold are wages in
        # 2 different base-period quarters.
        return (
            (high >= p.two_quarter_wage_minimum)
            & (second >= p.two_quarter_wage_minimum)
            & (total >= p.base_period_wage_minimum)
            & person("me_ui_meets_requalifying_test", period)
        )
