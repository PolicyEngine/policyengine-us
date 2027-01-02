from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    ui_wage_record_fits,
    whole_cents,
)


class ri_ui_monetarily_eligible(Variable):
    documentation = """
    Rhode Island UI monetary eligibility: the base-period wage tests of R.I.
    Gen. Laws § 28-44-11(b)(1) and, for a claimant paid in an earlier benefit
    year, the § 28-44-11(b)(2) test of wages earned since that year began
    (ri_ui_meets_requalifying_test).
    The test for 1.5 times the highest quarter compares wages in whole cents.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period, high-quarter and second-highest quarter wages
    must meet the necessary conditions listed in the _ui_wage_records module
    docstring. This is an input-consistency check, not a statutory test.
    High-quarter wages left at zero make the claimant ineligible.
    An omitted or negative second quarter leaves only the total and high
    quarter to check. A reported zero requires them to be equal.
    """

    value_type = bool
    entity = Person
    label = "Rhode Island UI monetary eligibility"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm"
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        high_cents = whole_cents(
            claim_wages(person)("ri_ui_high_quarter_wages", period)
        )
        base_cents = whole_cents(claim_wages(person)("ri_ui_base_period_wages", period))

        def meets_wage_tests(tree):
            p = tree.gov.states.ri.dlt.unemployment_insurance.eligibility
            minimum_wage = whole_cents(p.minimum_wage)
            regular = (
                reaches_multiple(high_cents, p.high_quarter_multiplier, minimum_wage)
                & reaches_multiple(
                    base_cents, p.base_period_high_quarter_multiplier, high_cents
                )
                & reaches_multiple(
                    base_cents, p.base_period_minimum_multiplier, minimum_wage
                )
            )
            return regular | reaches_multiple(
                base_cents, p.alternate_base_period_multiplier, minimum_wage
            )

        # The minimum wage of the day the benefit year began. The state settles these
        # tests when it sets up the claim (§ 28-44-39(a)(1)(i)).
        meets_tests = read_at_claim_start(
            person, period, parameters, "2015-01-01", meets_wage_tests
        )
        high_quarter = claim_wages(person)("ri_ui_high_quarter_wages", period)
        base_period = claim_wages(person)("ri_ui_base_period_wages", period)
        second = claim_wages(person)("ri_ui_second_high_quarter_wages", period)
        wage_record_fits = where(
            second < 0,
            ui_wage_record_fits(base_period, high_quarter),
            ui_wage_record_fits(base_period, high_quarter, second),
        )
        return (
            wage_record_fits
            & meets_tests
            & person("ri_ui_meets_requalifying_test", period)
        )
