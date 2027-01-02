from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ri_ui_weekly_benefit_amount(Variable):
    documentation = """
    Without a reported or confirmed second quarter, use the lowest weekly
    rate. The largest of the three remaining quarters must be at least their
    average, rounded up to the next cent, and cannot exceed the high quarter.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        def amount(tree):
            return weekly_amount(
                person, period, tree.gov.states.ri.dlt.unemployment_insurance.wba
            )

        # § 28-44-6(a)(6): the rates hold "throughout benefit years beginning on
        # or after July 1 of that year", so a claim from last year keeps its own.
        return read_at_claim_start(person, period, parameters, "2015-01-01", amount)


def weekly_amount(person, period, p):
    high = claim_wages(person)("ri_ui_high_quarter_wages", period)
    second = claim_wages(person)("ri_ui_second_high_quarter_wages", period)
    # § 28-44-6(a)(4), (7): 3.85% of the average of the two highest
    # quarters, rounded down to a whole dollar, within agency limits.
    # Work in whole cents before taking the percentage.
    high_cents = whole_cents(high)
    remaining = (
        whole_cents(claim_wages(person)("ri_ui_base_period_wages", period)) - high_cents
    )
    minimum_second = clip(np.ceil(remaining / 3), 0, high_cents)
    confirmed = person("ri_ui_two_quarters_with_wages", period)
    exact = confirmed & (remaining > 0) & (remaining <= high_cents)
    unreported = where(exact, remaining, minimum_second)
    two_quarters_cents = high_cents + where(second < 0, unreported, whole_cents(second))
    calculated = np.floor(np.round(two_quarters_cents * p.rate, 6) / 200)
    return clip(calculated, p.min_amount, p.max_amount)
