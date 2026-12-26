from policyengine_us.model_api import *


def reads_2026_amounts(person, period):
    """Whether a claim run for 2027 reads the amounts of December 31, 2026.

    A claim filed before January 3, 2027 keeps the amounts set when it was made.
    A negative start day says that the claim began in the year before. Only a
    repeat claim with no earlier weekly amount entered reads 2026's amounts. The
    model also takes off a second waiting week in 2027. For other claims, 2027's
    higher amounts partly make up for that, so they stay. ak_ui says more.
    """
    if period.start.year != 2027:
        return False
    began_in_2026 = person("unemployment_insurance_benefit_year_start_day", period) < 0
    repeat = person("unemployment_insurance_received_in_prior_benefit_year", period)
    earlier_amount = person(
        "unemployment_insurance_prior_weekly_benefit_amount", period
    )
    return began_in_2026 & repeat & (earlier_amount == 0)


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
        # Section 10
        "https://www.akleg.gov/basis/Bill/Text/34?Hsid=HB0302Z",
    )

    def formula_2027(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.wba
        wages = person("ak_ui_adjusted_base_period_wages", period)
        # The amounts HB 302 prints no longer rise by a constant step.
        return where(
            reads_2026_amounts(person, period),
            constant_step_amount(wages, parameters("2026-12-31")),
            min_(p.benefit_table.calc(wages), p.max_amount),
        )

    def formula(person, period, parameters):
        wages = person("ak_ui_adjusted_base_period_wages", period)
        return constant_step_amount(wages, parameters(period))
