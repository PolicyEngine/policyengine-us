from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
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
        # Compare whole cents: float32 dollars can land on the wrong side of a limit.
        high = whole_cents(person("ky_ui_high_quarter_wages", period))
        total = whole_cents(person("ky_ui_base_period_wages", period))
        last_two = whole_cents(person("ky_ui_last_two_quarters_wages", period))
        wba = whole_cents(person("ky_ui_weekly_benefit_amount", period))
        return (
            (high >= p.high_quarter_minimum * 100)
            & reaches_multiple(total, p.base_period_to_high_quarter_multiplier, high)
            & (total - high >= p.outside_high_quarter_minimum * 100)
            & reaches_multiple(last_two, p.last_two_quarters_wba_multiplier, wba)
            & person("ky_ui_meets_requalifying_test", period)
        )
