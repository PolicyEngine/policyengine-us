from policyengine_us.model_api import *


class fl_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Florida UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    documentation = """
    One twenty-sixth of high-quarter wages, rounded down to a whole dollar and
    kept within statutory limits, for a claimant who meets the base-period
    wage tests. It stays positive for one who fails only the § 443.091(2)
    requalifying test, which multiplies it; fl_ui is then zero.
    """
    defined_for = "fl_ui_meets_base_period_test"
    reference = "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.111.html"

    def formula_2026_01_01(person, period, parameters):
        # Fla. Stat. § 443.111(3): divide the high quarter wages by 26,
        # round down to a whole dollar, and apply the statutory limits.
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance.wba
        high_quarter_wages = person("fl_ui_high_quarter_wages", period)
        raw_weekly_benefit = np.floor(high_quarter_wages / p.divisor)
        return clip(raw_weekly_benefit, p.min_amount, p.max_amount)
