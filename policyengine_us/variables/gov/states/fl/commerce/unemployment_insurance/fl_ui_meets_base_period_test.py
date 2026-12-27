from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    ui_wage_record_fits,
    whole_cents,
)


class fl_ui_meets_base_period_test(Variable):
    documentation = """
    The base-period wage tests of Fla. Stat. § 443.111(2) and § 443.091(1)(g):
    wages in at least two base-period quarters, and base-period wages of at
    least 1.5 times high-quarter wages and at least $3,400.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, high-quarter wages and the number of
    quarters with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring. This is an input-consistency check, not
    a statutory test. High-quarter wages left at zero make the claimant
    ineligible. All three inputs must come from one assignment of wages to
    quarters, either as employers reported them or as reassigned to the
    quarter earned under Fla. Admin. Code r. 73B-11.016(1)(b), which lets
    reassigned wages be used in only one base period; a record that mixes the
    two can fail the check.
    """

    value_type = bool
    entity = Person
    label = "Meets the Florida UI base-period wage tests"
    definition_period = YEAR
    defined_for = StateCode.FL
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.111.html",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.091.html",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-73B-11-016",
    )

    def formula_2026_01_01(person, period, parameters):
        # Fla. Stat. § 443.111(2) and § 443.091(1)(g).
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance.eligibility
        high_quarter_wages = person("fl_ui_high_quarter_wages", period)
        base_period_wages = person("fl_ui_base_period_wages", period)
        quarters_with_wages = person("fl_ui_quarters_with_wages", period)
        meets_quarters_test = quarters_with_wages >= p.min_quarters_with_wages
        meets_wages_minimum = base_period_wages >= p.min_base_period_wages
        meets_multiplier = reaches_multiple(
            whole_cents(base_period_wages),
            p.min_base_period_wages_multiplier,
            whole_cents(high_quarter_wages),
        )
        wage_record_fits = ui_wage_record_fits(
            base_period_wages,
            high_quarter_wages,
            quarters_with_wages=quarters_with_wages,
        )
        return wage_record_fits & (
            meets_quarters_test & meets_wages_minimum & meets_multiplier
        )
