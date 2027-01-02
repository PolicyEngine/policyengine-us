from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class me_ui_benefits_already_paid(Variable):
    documentation = """
    What Maine paid in regular benefits on the claim for the weeks of its benefit
    year that ended before January 1. 26 M.R.S. § 1191(4) limits "The maximum
    amount of benefits that may be paid to any eligible individual with respect
    to any benefit year", so me_ui pays no more than this amount leaves. The
    dependents' allowances are paid on top and are not part of it.

    It is zero for a claim that begins this year. A claim from last year, with a
    negative unemployment_insurance_benefit_year_start_day, takes the first of these:
    - The amount entered in me_ui_benefits_already_paid_reported.
    - The model's own regular benefit for the year before, if that year's inputs
      describe the claim: a positive start day, weeks_unemployed and wages that
      meet the minimums. Enter the state for that year too. Two claims can't begin
      in one year, because a new benefit year begins "after the end of the
      worker's last preceding benefit year" (§ 1043(5)).
    - Zero, if it began too late last year to have a paid week before January 1.
    - -1, which means that nothing shows what was paid. The claim then gets a full
      maximum benefit amount this year.
    """

    value_type = float
    entity = Person
    label = "Maine UI regular benefits paid on the claim before this year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/26/title26sec1043.html",
    )

    def formula(person, period, parameters):
        days = person("unemployment_insurance_benefit_year_start_day", period)
        amount = where(weeks_before_this_year(person, period, parameters) > 0, -1, 0)
        # Ask for the year before only if someone's claim runs over from it. Parameters
        # have no values before the first modeled year.
        if np.any(days < 0) and period.start.year > FIRST_MODELED_YEAR:
            last_year = period.last_year
            began_then = -days <= last_year.size_in_days
            last_days = person(
                "unemployment_insurance_benefit_year_start_day", last_year
            )
            described = (days < 0) & began_then & (last_days > 0)
            if np.any(described):
                described = (
                    described
                    & (person("weeks_unemployed", last_year) > 0)
                    & person("me_ui_monetarily_eligible", last_year)
                )
                paid = person("me_ui_weekly_regular_payable", last_year) * person(
                    "me_ui_paid_weeks", last_year
                )
                maximum = person("me_ui_maximum_benefit_amount", last_year)
                amount = where(described, min_(paid, maximum), amount)
        entered = person("me_ui_benefits_already_paid_reported", period)
        return where((days < 0) & (entered >= 0), entered, amount)


def weeks_before_this_year(person, period, parameters):
    """Return how many weeks of each claim can have been paid before January 1.

    They are the claim's whole weeks by then, without the waiting week.
    """
    p = parameters(period).gov.states.me.dol.unemployment_insurance
    days = person("unemployment_insurance_benefit_year_start_day", period)
    return max_(max_(-days, 0) // 7 - p.waiting_weeks, 0)


def benefits_left(person, period):
    """Return what each claim's maximum benefit amount still leaves for this year."""
    maximum = person("me_ui_maximum_benefit_amount", period)
    already_paid = person("me_ui_benefits_already_paid", period)
    return max_(maximum - max_(already_paid, 0), 0)


def runs_out_as_shown(person, period):
    """Return whether the inputs show that each claim from last year runs out of
    money by the end of this year.
    """
    this_year = person("me_ui_weekly_regular_payable", period) * person(
        "me_ui_paid_weeks", period
    )
    was_paid = person("me_ui_benefits_already_paid", period) > 0
    return was_paid & (this_year >= benefits_left(person, period))


def possible_cut(person, period, parameters):
    """Return how much smaller each claim's last payment can be than the model's.

    It is zero unless nothing shows what the claim was paid before January 1, and the
    money can run out this year. The size of the last payment follows from the maximum
    benefit amount if every week was paid like this year's. Only whether it falls in
    this year is unknown.
    """
    unknown = person("me_ui_benefits_already_paid", period) < 0
    maximum = person("me_ui_maximum_benefit_amount", period)
    regular = person("me_ui_weekly_regular_payable", period)
    paid_weeks = person("me_ui_paid_weeks", period)
    weeks = weeks_before_this_year(person, period, parameters) + paid_weeks
    can_run_out = unknown & (paid_weeks > 0) & (regular * weeks > maximum)
    last_payment = maximum % where(regular > 0, regular, 1)
    return where(can_run_out & (last_payment > 0), regular - last_payment, 0)
