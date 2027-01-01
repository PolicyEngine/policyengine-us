from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states.unemployment_insurance_benefits_already_paid import (
    read_for_known_balance,
)


class hi_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Hawaii UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        "https://labor.hawaii.gov/ui/tax-rate-schedule-and-weekly-benefit-amount/",
    )

    def formula(person, period, parameters):
        def amount(tree):
            return weekly_amount(
                person, period, tree.gov.states.hi.dlir.unemployment_insurance.wba
            )

        return read_for_known_balance(person, period, parameters, "2020-01-01", amount)


def weekly_amount(person, period, p):
    # HRS § 383-22(b): one twenty-first of high-quarter wages, computed to
    # the next higher multiple of $1, at least $5 and at most the annual
    # maximum weekly benefit amount.
    high_quarter_wages = claim_wages(person)("hi_ui_high_quarter_wages", period)
    rounded_amount = np.ceil(high_quarter_wages / p.divisor)
    return min_(max_(rounded_amount, p.min_amount), p.max_amount)


def amount_for_tests(person, period, parameters, claim_cents):
    """Return the weekly amount, in cents, that a claim's wage tests take.

    That is ``claim_cents``, from the limits of the year the claim began. The weekly
    payment can still use this year's limits, if the amount already paid isn't
    entered. Then a claim with earnings could be paid more than twice what the law
    gives, so a claim of that kind keeps this year's amount in its tests.
    """
    earnings = whole_cents(max_(person("hi_ui_gross_weekly_earnings", period), 0))
    partial = parameters(period).gov.states.hi.dlir.unemployment_insurance.partial
    excess_earnings = max_(earnings - whole_cents(partial.disregard), 0)
    annual_cents = whole_cents(person("hi_ui_weekly_benefit_amount", period))

    def payable(cents):
        # As in hi_ui_weekly_payable, in cents.
        benefit = np.ceil((cents - excess_earnings) / 100) * 100
        return where(earnings < cents, benefit, 0)

    return where(
        payable(annual_cents) > 2 * payable(claim_cents), annual_cents, claim_cents
    )


def claim_amount_for_tests(person, period, parameters):
    """Return the weekly amount, in dollars, for the base-period wage test."""
    annual = person("hi_ui_weekly_benefit_amount", period)
    began_last_year = (
        person("unemployment_insurance_benefit_year_start_day", period) < 0
    )
    if not began_last_year.any():
        return annual

    def amount(tree):
        return weekly_amount(
            person, period, tree.gov.states.hi.dlir.unemployment_insurance.wba
        )

    claim = read_at_claim_start(person, period, parameters, "2020-01-01", amount)
    tested = amount_for_tests(person, period, parameters, whole_cents(claim)) / 100
    return where(began_last_year, tested, annual)
