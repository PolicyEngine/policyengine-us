from policyengine_us.model_api import *


class az_ui_weekly_benefit_amount(Variable):
    documentation = """
    Unreduced weekly award, capped and rounded to the nearest dollar.

    The minimum payable to an eligible claimant follows from the monetary
    eligibility tests. Section 23-779 sets no separate dollar floor.
    """

    value_type = float
    entity = Person
    label = "Arizona UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/23/00779.htm"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance.wba
        high_quarter_wages = person("az_ui_high_quarter_wages", period)
        weekly_benefit = min_(high_quarter_wages / p.divisor, p.max_amount)
        return np.floor(weekly_benefit + 0.5)
