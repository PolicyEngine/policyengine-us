from policyengine_us.model_api import *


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
    R994-403-104g(3), which lifts the test if it paid none. If the earlier
    weekly benefit amount is left at zero, the model uses the new one, which is
    its own choice. Amounts are compared in whole cents. ut_ui says what to
    enter.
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
        # A prior amount left at zero is unknown, so the new one stands in.
        lower_wba = where(prior_wba > 0, min_(prior_wba, new_wba), new_wba)
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * lower_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
