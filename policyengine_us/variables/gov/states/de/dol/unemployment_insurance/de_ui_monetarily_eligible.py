from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class de_ui_monetarily_eligible(Variable):
    """Monetary eligibility under 19 Del. C. § 3315(6)a. Base-period wages
    must be at least 36 times the weekly benefit amount, or short of that by
    no more than $180 (with the weekly benefit then reduced under
    de_ui_weekly_benefit_amount), and in no case less than $720.

    Because § 3313(t) sets the weekly benefit at 1/46 of the 2 highest
    quarters' wages, base-period wages that include those quarters meet the
    36-times test whenever that 1/46 share is at least $20. The test and the
    $180 tolerance bind only when the $20 minimum raises the weekly benefit,
    and there the $720 floor decides eligibility.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period, high-quarter and second-highest quarter wages
    must meet the necessary conditions listed in the _ui_wage_records module
    docstring. This is an input-consistency check, not a statutory test.
    High-quarter wages left at zero make the claimant ineligible.
    Second-highest quarter wages left at zero while base-period wages exceed
    high-quarter wages also make the claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Delaware Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.eligibility
        unreduced_wba = person("de_ui_unreduced_weekly_benefit_amount", period)
        base_period_wages = person("de_ui_base_period_wages", period)
        required_wages = p.wba_multiplier * unreduced_wba
        shortfall = max_(required_wages - base_period_wages, 0)
        # A zero shortfall meets the 36-times test outright; a positive one up
        # to the tolerance qualifies with a reduced weekly benefit.
        within_tolerance = shortfall <= p.shortfall_tolerance
        meets_floor = base_period_wages >= p.min_base_period_wages
        wage_record_fits = ui_wage_record_fits(
            base_period_wages,
            person("de_ui_high_quarter_wages", period),
            second_high_quarter_wages=person("de_ui_second_high_quarter_wages", period),
        )
        return wage_record_fits & within_tolerance & meets_floor
