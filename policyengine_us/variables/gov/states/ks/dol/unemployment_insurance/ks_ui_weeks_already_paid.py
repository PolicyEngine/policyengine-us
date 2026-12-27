from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    continues_last_years_claim,
    explain_reported_amount,
    has_weeks_entered,
    read_last_year,
)
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._weekly_payable import (
    weekly_payable,
)


class ks_ui_weeks_already_paid(Variable):
    documentation = """
    Weeks for which Kansas paid benefits on the claim's benefit year before January
    1 of this year. The law sets the "maximum number of weeks of benefits allowed
    in a benefit year" (K.S.A. 44-704(j)(2)), so ks_ui takes these off
    ks_ui_max_weeks. It is zero if ks_ui_benefits_already_paid is.

    The model counts the weeks it paid itself the year before, when that year's
    inputs describe the same claim. If a smaller amount is entered in
    ks_ui_benefits_already_paid_reported, it counts only the weeks that paid it.
    With an entered amount, this is at least the fewest weeks that can have paid
    it, at the full weekly benefit amount. Partial payments take more weeks. If
    the amount is entered without last year's inputs, count in weeks_unemployed
    only the weeks for which the claim can still be paid.

    Last year's inputs can describe the same claim without its wages. Then the
    model takes last year's ks_ui_gross_weekly_earnings off the claim's own weekly
    benefit amount, as the law does for a week with earnings (44-704(f)), and
    divides the amount paid by the rest. That amount is last year's ks_ui, or the
    one in ks_ui_benefits_already_paid_reported. If last year's earnings are blank,
    or not below the weekly benefit amount, the model counts full payments.

    Some weeks can have paid the full amount and others a reduced one. So the model
    counts no more weeks than last year's weeks_unemployed after the waiting week.
    Without those weeks, the dollars alone don't show how many weeks paid them. So
    last year's ks_ui beside weekly earnings then describes no claim, and ks_ui says
    what the claim gets. An amount in ks_ui_benefits_already_paid_reported still
    counts, with the fewest weeks that can have paid it.

    If last year's start day is blank, last year can still explain an amount in
    ks_ui_benefits_already_paid_reported. If its ks_ui_gross_weekly_earnings are
    above zero, the model multiplies the pay for a week with those earnings by the
    weeks out of work after the waiting week, within the claim's weeks and maximum
    benefit. If that is the amount, to the whole dollar, those weeks count. If not,
    this is the fewest weeks that can have paid it, and ks_ui says what the claim
    gets.
    """

    value_type = int
    entity = Person
    label = "Kansas UI weeks paid on the claim before this year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        already_paid = person("ks_ui_benefits_already_paid", period)
        is_entered = person("ks_ui_benefits_already_paid_reported", period) >= 0
        weekly_benefit_amount = person("ks_ui_weekly_benefit_amount", period)
        full_weeks = np.ceil(already_paid / weekly_benefit_amount)
        weeks = where(is_entered, full_weeks, 0)
        # With last year's start day blank, that year can still explain the amount.
        explained_weeks, _ = explain_reported_amount(person, period, parameters)
        weeks = where(explained_weeks > 0, explained_weeks, weeks)
        same_claim = continues_last_years_claim(person, period)
        # As in benefits_already_paid, ask for the year before only if a claim runs
        # over from it.
        if np.any(same_claim):
            last_year = period.last_year
            # An entered amount replaces the model's own, so a smaller one takes
            # fewer weeks.
            paid_by_model = read_last_year(
                person, period, parameters, "ks_ui", same_claim
            )
            paid = where(is_entered, min_(paid_by_model, already_paid), paid_by_model)
            payable = read_last_year(
                person, period, parameters, "ks_ui_weekly_payable", same_claim
            )
            # A last payment that the maximum cuts short still takes a week. If last
            # year's ks_ui is entered without the wages behind it, count the fewest
            # weeks that can have paid it.
            weekly = where(payable > 0, payable, weekly_benefit_amount)
            weeks_last_year = np.ceil(paid / weekly)
            earlier_weeks = person("ks_ui_weeks_already_paid", last_year)
            weeks = where(
                same_claim, max_(weeks, weeks_last_year + earlier_weeks), weeks
            )
            # Without last year's wages, take last year's earnings off the claim's own
            # weekly amount.
            p = parameters(last_year).gov.states.ks.dol.unemployment_insurance
            reduced = weekly_payable(
                weekly_benefit_amount,
                person("ks_ui_gross_weekly_earnings", last_year),
                p.partial.disregard_rate,
            )
            uses_reduced = same_claim & (payable <= 0) & (reduced > 0)
            reduced_weeks = np.ceil(
                already_paid / where(uses_reduced, reduced, weekly_benefit_amount)
            )
            weeks = where(uses_reduced, reduced_weeks, weeks)
            # Some of the weeks can have paid the full amount. So the claim had no more
            # paid weeks than weeks out of work after the waiting week.
            has_weeks = same_claim & has_weeks_entered(person, last_year)
            weeks_out = person("weeks_unemployed", last_year)
            most_weeks = max_(weeks_out - p.waiting_weeks, full_weeks)
            weeks = where(has_weeks, min_(weeks, most_weeks), weeks)
        return where(already_paid > 0, weeks, 0)
