from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    meets_prior_amount_test,
)


class ut_ui_meets_requalifying_test(Variable):
    documentation = """
    The wage test for a later benefit year. Utah Code § 35A-4-403(1)(g)(i) asks
    a person "applying for benefits in a successive benefit year" for
    "subsequent employment since the effective date of the preceding benefit
    year equal to at least six times the individual's weekly benefit amount, in
    insured work". R994-403-104g(2)(c) uses the weekly benefit amount "of the
    original or subsequent claim, whichever is lower".

    A claimant not marked as paid in the preceding benefit year, the default,
    meets the test whatever the other inputs say. The statute does not say that
    the earlier year must have paid benefits; the model follows
    R994-403-104g(3), which lifts the test if it paid none. With no earlier
    amount, use the lower of the new amount and the highest maximum in force
    before this calendar year. Runs before 2026, and claims that began last year
    (a negative start day), use the new amount. Compare whole cents. ut_ui says
    what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the Utah UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-403-104g",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        new_wba = person("ut_ui_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        wba = parameters.gov.states.ut.dws.unemployment_insurance.wba
        # Runs before 2026 pay up to 2026's maximum, so their test keeps it as well.
        maximum = (
            wba.earlier_claim_max_amount
            if period.start.year >= 2026
            else wba.max_amount
        )
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        has_requalified = meets_prior_amount_test(
            wages,
            p.requalifying_wba_multiple,
            prior_wba,
            maximum,
            period.start.year,
            new_wba,
            start_day,
        )
        return ~paid_in_prior_benefit_year | has_requalified
