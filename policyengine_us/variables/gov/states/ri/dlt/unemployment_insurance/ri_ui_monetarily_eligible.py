from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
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
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.eligibility
        # A claim that began last year was tested with last year's minimum wage.
        # Parameters have no values before the first modeled year.
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        began_last_year = start_day < 0
        minimum_wage = p.minimum_wage
        if period.start.year > FIRST_MODELED_YEAR and began_last_year.any():
            last_year = parameters(
                period.last_year
            ).gov.states.ri.dlt.unemployment_insurance.eligibility
            minimum_wage = where(
                began_last_year, last_year.minimum_wage, p.minimum_wage
            )
        high_quarter = claim_wages(person)("ri_ui_high_quarter_wages", period)
        base_period = claim_wages(person)("ri_ui_base_period_wages", period)
        regular_test = (
            (high_quarter >= p.high_quarter_multiplier * minimum_wage)
            & reaches_multiple(
                whole_cents(base_period),
                p.base_period_high_quarter_multiplier,
                whole_cents(high_quarter),
            )
            & (base_period >= p.base_period_minimum_multiplier * minimum_wage)
        )
        alternate_test = (
            base_period >= p.alternate_base_period_multiplier * minimum_wage
        )
        second = claim_wages(person)("ri_ui_second_high_quarter_wages", period)
        wage_record_fits = where(
            second < 0,
            ui_wage_record_fits(base_period, high_quarter),
            ui_wage_record_fits(base_period, high_quarter, second),
        )
        return (
            wage_record_fits
            & (regular_test | alternate_test)
            & person("ri_ui_meets_requalifying_test", period)
        )
