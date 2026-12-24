from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    nearest_cents,
    reading_error_cents,
    ui_wage_record_fits,
)


class ks_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for Kansas Unemployment Insurance: base-period wages of
    at least 30 times the weekly benefit amount, and wages in more than one
    quarter (K.S.A. 44-705(e)).

    A claimant who falls short of ks_ui_meets_requalifying_test loses some
    wages under the same section. Both tests then use the wages left, entered
    in the three inputs whose names end in "after_removal", and the weekly
    benefit amount they give. As the model reads the law, the full record need
    not meet the two tests, and a claimant who meets the requalifying test
    keeps the full record, even if it is the one that fails.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, high-quarter wages and the number of
    quarters with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring. For a claimant who falls short, the full
    record and the wages left must each meet them. The wages left also need a
    highest quarter, a total and a number of quarters no larger than the full
    record's, and a total that is lower by at least as much as the highest
    quarter is. One cent less is allowed, because amounts that carry over into
    a later year are each rounded to a cent. These are input-consistency
    checks, not statutory tests. High-quarter wages left at zero make the
    claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Kansas Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.eligibility
        meets_test = person("ks_ui_meets_requalifying_test", period)
        high = person("ks_ui_high_quarter_wages", period)
        total = person("ks_ui_base_period_wages", period)
        quarters = person("ks_ui_quarters_with_wages", period)
        high_left = person("ks_ui_high_quarter_wages_after_removal", period)
        total_left = person("ks_ui_base_period_wages_after_removal", period)
        quarters_left = person("ks_ui_quarters_with_wages_after_removal", period)
        # The wages that the claim rests on.
        high_used = where(meets_test, high, high_left)
        total_used = where(meets_test, total, total_left)
        quarters_used = where(meets_test, quarters, quarters_left)
        records_fit = ui_wage_record_fits(
            total, high, quarters_with_wages=quarters
        ) & ui_wage_record_fits(
            total_used, high_used, quarters_with_wages=quarters_used
        )
        # Taking wages out can't raise the highest quarter, the total or the count,
        # and it lowers the total by at least as much as the highest quarter. Amounts
        # carried into a later year are each rounded, which can shift that by a cent.
        high_fall = nearest_cents(high) - nearest_cents(high_left)
        total_fall = nearest_cents(total) - nearest_cents(total_left)
        reading_error = (
            reading_error_cents(high)
            + reading_error_cents(high_left)
            + reading_error_cents(total)
            + reading_error_cents(total_left)
        )
        left_fits_full = (
            (high_fall >= 0)
            & (total_fall >= 0)
            & (high_fall - total_fall <= 1 + reading_error)
            & (quarters_left <= quarters)
        )
        wba = person("ks_ui_weekly_benefit_amount", period)
        return (
            records_fit
            & (meets_test | left_fits_full)
            & (total_used >= p.wba_multiplier * wba)
            & (quarters_used >= p.quarters_with_wages)
        )
