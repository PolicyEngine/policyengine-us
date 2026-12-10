from policyengine_us.model_api import *


class fl_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Florida Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.FL
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.111.html",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.091.html",
    )

    def formula_2026_01_01(person, period, parameters):
        # Fla. Stat. § 443.111(2) and § 443.091(1)(g).
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance.eligibility
        high_quarter_wages = person("fl_ui_high_quarter_wages", period)
        base_period_wages = person("fl_ui_base_period_wages", period)
        quarters_with_wages = person("fl_ui_quarters_with_wages", period)
        meets_quarters_test = quarters_with_wages >= p.min_quarters_with_wages
        meets_wages_minimum = base_period_wages >= p.min_base_period_wages
        meets_multiplier = (
            base_period_wages >= high_quarter_wages * p.min_base_period_wages_multiplier
        )
        return meets_quarters_test & meets_wages_minimum & meets_multiplier
