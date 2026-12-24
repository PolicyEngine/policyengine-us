from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    ui_wage_record_fits,
    whole_cents,
)
from policyengine_us.variables.gov.states._ui_wages_left import ui_wages_left_fit


class dc_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for District of Columbia Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/51-107"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        meets_test = person("dc_ui_meets_requalifying_test", period)
        high = person("dc_ui_high_quarter_wages", period)
        total = person("dc_ui_base_period_wages", period)
        quarters = person("dc_ui_quarters_with_wages", period)
        high_left = person("dc_ui_high_quarter_wages_after_removal", period)
        total_left = person("dc_ui_base_period_wages_after_removal", period)
        quarters_left = person("dc_ui_quarters_with_wages_after_removal", period)
        # The wages that the claim rests on.
        high_used = where(meets_test, high, high_left)
        total_used = where(meets_test, total, total_left)
        quarters_used = where(meets_test, quarters, quarters_left)
        # § 51-107(c)(2) excludes high-quarter wages above those necessary
        # for the maximum WBA when applying the 1.5-times test.
        high_quarter_for_test = min_(high_used, p.wba.max_amount * p.wba.divisor)
        meets_multiplier_with_tolerance = reaches_multiple(
            whole_cents(total_used) + p.eligibility.multiplier_tolerance * 100,
            p.eligibility.base_period_wages_multiplier,
            whole_cents(high_quarter_for_test),
        )
        wages_left_are_possible = ui_wage_record_fits(
            total_left, high_left, quarters_with_wages=quarters_left
        ) & ui_wages_left_fit(
            total, total_left, (high,), (high_left,), quarters, quarters_left
        )
        # A claimant paid in the earlier year needs covered pay for work since.
        was_paid = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages_since = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        has_worked_since = ~was_paid | (whole_cents(wages_since) > 0)
        return (
            (high_used >= p.eligibility.min_high_quarter_wages)
            & (total_used >= p.eligibility.min_base_period_wages)
            & (quarters_used >= p.eligibility.min_quarters_with_wages)
            & meets_multiplier_with_tolerance
            & (meets_test | wages_left_are_possible)
            & has_worked_since
        )
