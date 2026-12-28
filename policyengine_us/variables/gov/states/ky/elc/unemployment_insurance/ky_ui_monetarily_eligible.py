from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    reading_error_cents,
    whole_cents,
)


class ky_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the base-period wage tests of KRS 341.350(6) and,
    with an earlier benefit year, the KRS 341.355 test of wages earned since
    that year began (ky_ui_meets_requalifying_test). The law makes the second
    test a bar on benefits for a week, not a condition for starting a benefit
    year. The model applies it here because it bars every payment.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Kentucky Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=39674#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.eligibility
        high = person("ky_ui_high_quarter_wages", period)
        total = person("ky_ui_base_period_wages", period)
        last_two = person("ky_ui_last_two_quarters_wages", period)
        wba = person("ky_ui_weekly_benefit_amount", period)
        high_cents = whole_cents(high)
        total_cents = whole_cents(total)
        # Wages carried from an earlier year grew with incomes, so they have
        # fractions of a cent.
        entered = all(
            has_input_for_period(person.simulation, name, period)
            for name in (
                "ky_ui_high_quarter_wages",
                "ky_ui_base_period_wages",
                "ky_ui_last_two_quarters_wages",
            )
        )
        # Keep the dollar comparisons for them, and where storage can lose a
        # whole cent.
        base_passes = where(
            (not entered)
            | (reading_error_cents(high) > 0)
            | (reading_error_cents(total) > 0),
            (high >= p.high_quarter_minimum)
            & (total >= p.base_period_to_high_quarter_multiplier * high)
            & (total - high >= p.outside_high_quarter_minimum),
            (high_cents >= whole_cents(p.high_quarter_minimum))
            & reaches_multiple(
                total_cents, p.base_period_to_high_quarter_multiplier, high_cents
            )
            & (total_cents - high_cents >= whole_cents(p.outside_high_quarter_minimum)),
        )
        last_two_passes = where(
            (not entered)
            | (reading_error_cents(last_two) > 0)
            | (reading_error_cents(wba) > 0),
            last_two >= p.last_two_quarters_wba_multiplier * wba,
            reaches_multiple(
                whole_cents(last_two),
                p.last_two_quarters_wba_multiplier,
                whole_cents(wba),
            ),
        )
        return (
            base_passes
            & last_two_passes
            & person("ky_ui_meets_requalifying_test", period)
        )
