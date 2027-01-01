from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)
from policyengine_us.variables.gov.states.hi.dlir.unemployment_insurance.hi_ui_weekly_benefit_amount import (
    claim_amount_for_tests,
)


class hi_ui_monetarily_eligible(Variable):
    documentation = """
    Hawaii UI monetary eligibility under HRS § 383-29(a)(5): base-period
    wages of at least 26 times the weekly benefit amount as HRS § 383-22(b)
    determines it, and wages in at least two base-period quarters. That
    weekly benefit amount is one twenty-first of high-quarter wages, raised
    to the next whole dollar, at least $5 and at most the annual maximum.

    A claimant with an earlier benefit year must also meet the same
    paragraph's test of wages paid for work since that year began
    (hi_ui_meets_requalifying_test). A claimant who fails any of these tests
    is paid nothing.

    HAR § 12-5-1 directs the § 383-29(a)(5) tests to use one twenty-first of
    high-quarter wages before rounding to a whole dollar. The model uses the
    statute's whole-dollar amount in both the 26-times test and the test for a
    later benefit year. Whether the regulation governs is an open question.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, high-quarter wages and the number of
    quarters with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring. This is an input-consistency check, not
    a statutory test. High-quarter wages left at zero make the claimant
    ineligible.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Hawaii Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        # HAR § 12-5-1: weekly benefit amount
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance.eligibility
        # HRS § 383-22(b) weekly benefit amount: rounded up to a whole dollar,
        # with the $5 minimum and the annual maximum.
        # A claim that runs past January 1 was tested with the maximum of its own year.
        weekly_benefit_amount = claim_amount_for_tests(person, period, parameters)
        base_period_wages = claim_wages(person)("hi_ui_base_period_wages", period)
        quarters_with_wages = person("hi_ui_quarters_with_wages", period)
        meets_wages_test = base_period_wages >= p.wba_multiple * weekly_benefit_amount
        meets_quarters_test = quarters_with_wages >= p.min_quarters_with_wages
        wage_record_fits = ui_wage_record_fits(
            base_period_wages,
            claim_wages(person)("hi_ui_high_quarter_wages", period),
            quarters_with_wages=quarters_with_wages,
        )
        meets_requalifying_test = person("hi_ui_meets_requalifying_test", period)
        return (
            wage_record_fits
            & meets_wages_test
            & meets_quarters_test
            & meets_requalifying_test
        )
