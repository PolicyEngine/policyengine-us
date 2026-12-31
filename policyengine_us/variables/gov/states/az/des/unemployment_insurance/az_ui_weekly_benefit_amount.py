from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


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
        # Whole cents, as the eligibility tests read these wages.
        high_quarter_cents = whole_cents(person("az_ui_high_quarter_wages", period))
        weekly_benefit = min_(high_quarter_cents / (p.divisor * 100), p.max_amount)
        return np.floor(weekly_benefit + 0.5)
