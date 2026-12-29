from policyengine_us.model_api import *


def continued_repeat_claim(person, period):
    """Whether a repeat claim with no earlier weekly amount entered began last year.

    A negative start day says that it did. ak_ui says why other claims from last
    year are worked out differently.
    """
    began_last_year = (
        person("unemployment_insurance_benefit_year_start_day", period) < 0
    )
    repeat = person("unemployment_insurance_received_in_prior_benefit_year", period)
    earlier_amount = person(
        "unemployment_insurance_prior_weekly_benefit_amount", period
    )
    return began_last_year & repeat & (earlier_amount == 0)


def continued_claim(person, period):
    """Claims from last year with known payments or a waiting week this year."""
    start = person("unemployment_insurance_benefit_year_start_day", period)
    paid = person("unemployment_insurance_benefits_already_paid", period)
    return continued_repeat_claim(person, period) | (
        (start < 0) & ((start > -7) | (paid > 0))
    )


def prior_schedule_date(period):
    """Last day of the old schedule in a transition year."""
    return {2009: "2008-12-31", 2027: "2026-12-31"}.get(period.start.year)


def uses_prior_schedule(person, period):
    continued = continued_claim(person, period)
    if period.start.year == 2027:
        start = person("unemployment_insurance_benefit_year_start_day", period)
        return continued | ((start >= 1) & (start < 3))
    return continued


def constant_step_amount(wages, parameters):
    """The schedule through 2026, from the parameters of one date."""
    p = parameters.gov.states.ak.dol.unemployment_insurance
    # The benefit schedule starts at the minimum base-period wages.
    start = p.eligibility.min_base_period_wages
    increments = np.floor((wages - start) / p.wba.wage_increment)
    amount = p.wba.min_amount + increments * p.wba.benefit_increment
    return min_(amount, p.wba.max_amount)


class ak_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly benefit amount excluding dependents"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://labor.alaska.gov/news/2008/news08-87.pdf",
        # Section 10
        "https://www.akleg.gov/basis/Bill/Text/34?Hsid=HB0302Z",
    )

    def formula(person, period, parameters):
        wages = person("ak_ui_adjusted_base_period_wages", period)
        if period.start.year >= 2027:
            # The amounts HB 302 prints no longer rise by a constant step.
            p = parameters(period).gov.states.ak.dol.unemployment_insurance.wba
            amount = min_(p.benefit_table.calc(wages), p.max_amount)
        else:
            amount = constant_step_amount(wages, parameters(period))
        prior = prior_schedule_date(period)
        if prior is None:
            return amount
        return where(
            uses_prior_schedule(person, period),
            constant_step_amount(wages, parameters(prior)),
            amount,
        )
