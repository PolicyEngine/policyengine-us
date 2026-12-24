from policyengine_us.model_api import *


class ma_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Massachusetts Unemployment Insurance"
    documentation = """
    Whether a claimant meets the base-period wage tests of M.G.L. c. 151A,
    § 24(a) and, if paid benefits in an earlier Massachusetts benefit year,
    the § 31 test for a later one (ma_ui_meets_requalifying_test).
    """
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section24",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section31",
        "https://www.mass.gov/doc/board-of-review-decision-352-n42m-l6f5/download#page=4",
    )
    defined_for = StateCode.MA

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance.eligibility
        base_period_wages = person("ma_ui_base_period_wages", period)
        weekly_benefit_amount = person("ma_ui_weekly_benefit_amount", period)
        return (
            (weekly_benefit_amount > 0)
            & (base_period_wages >= p.min_base_period_wages)
            & (base_period_wages >= p.weekly_benefit_multiplier * weekly_benefit_amount)
            & person("ma_ui_meets_requalifying_test", period)
        )
