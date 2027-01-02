from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    claim_waiting_weeks,
    continues_last_years_claim,
    has_weeks_entered,
    leaves_out_last_years_weeks,
    read_last_year,
    valid_paid_weeks,
    weekly_earnings,
)
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._weekly_payable import (
    fewest_weeks_paid,
    weekly_payable,
)


class ks_ui_weeks_already_paid(Variable):
    documentation = """
    Weeks for which Kansas paid benefits on the claim's benefit year before January
    1 of this year. The law sets the "maximum number of weeks of benefits allowed
    in a benefit year" (K.S.A. 44-704(j)(2)), so ks_ui takes these off
    ks_ui_max_weeks. It is zero if ks_ui_benefits_already_paid is.

    Enter ks_ui_weeks_already_paid_reported this year with actual dollars
    to count partial weeks directly. Exclude an unpaid waiting week. The count
    must fit the claim limit, the weeks available after waiting when known,
    and the full weekly rate. Otherwise the model estimates the count.

    Without such a count the model counts the weeks it paid itself the year before, when that year's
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
    what the claim gets.

    An amount in ks_ui_benefits_already_paid_reported still counts without those
    weeks. If last year has the claim's start day and weekly earnings, the model counts
    the fewest weeks that give exactly the amount, some paid in full and some reduced
    by those earnings. At $408 a week, a week with earnings of $307 pays $203. Then
    $2,030 is 10 reduced weeks, because no other number of weeks gives it. If no number
    does, the model counts full payments, rounded up. If more than one does, it counts
    the fewest: at $408 and $204, $1,632 is 4 full weeks or 8 reduced ones, and the
    model takes 4. Last year's weeks_unemployed settles it.

    If last year's start day is blank, that year's weeks_unemployed and
    ks_ui_gross_weekly_earnings can be those of an earlier claim, so they count for
    nothing here. Beside an amount in ks_ui_benefits_already_paid_reported, this is
    then the fewest weeks that can have paid it. If last year has weekly earnings,
    ks_ui says what the claim gets.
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
        same_claim = continues_last_years_claim(person, period)
        lacks_weeks = is_entered & leaves_out_last_years_weeks(person, period)
        last_year = period.last_year
        # As in benefits_already_paid, ask for the year before only if a claim runs
        # over from it.
        if np.any(same_claim | lacks_weeks):
            # What a week with last year's earnings pays at the claim's own weekly
            # amount.
            p = parameters(last_year).gov.states.ks.dol.unemployment_insurance
            reduced = weekly_payable(
                weekly_benefit_amount,
                weekly_earnings(person, last_year, parameters),
                p.partial.disregard_rate,
            )
        if np.any(lacks_weeks):
            max_weeks = person("ks_ui_max_weeks", period)
            fewest = fewest_weeks_paid(
                already_paid, weekly_benefit_amount, reduced, max_weeks
            )
            weeks = where(lacks_weeks, fewest, weeks)
        if np.any(same_claim):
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
            uses_reduced = same_claim & (payable <= 0) & (reduced > 0)
            reduced_weeks = np.ceil(
                already_paid / where(uses_reduced, reduced, weekly_benefit_amount)
            )
            weeks = where(uses_reduced, reduced_weeks, weeks)
            # Some of the weeks can have paid the full amount. So the claim had no more
            # paid weeks than weeks out of work after the waiting week.
            has_weeks = same_claim & has_weeks_entered(person, last_year)
            weeks_out = person("weeks_unemployed", last_year)
            waiting = claim_waiting_weeks(person, last_year, parameters)
            most_weeks = max_(weeks_out - waiting, full_weeks)
            weeks = where(has_weeks, min_(weeks, most_weeks), weeks)
        count = person("ks_ui_weeks_already_paid_reported", period)
        valid = valid_paid_weeks(person, period, already_paid)
        if np.any(same_claim):
            # A count can include a waiting week that Kansas paid later.
            unpaid = claim_waiting_weeks(person, last_year, parameters, weeks_out)
            valid = valid & (~has_weeks | (count <= weeks_out - unpaid))
        return where(valid, count, where(already_paid > 0, weeks, 0))
