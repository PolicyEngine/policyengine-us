from policyengine_us.model_api import *


class nc_ui_meets_requalifying_test(Variable):
    documentation = """
    The G.S. 96-14.1(b) test for a later benefit year: "A valid claim for a
    second benefit year is one that meets the employment and wage standards in
    this subsection since the beginning date of the prior benefit year and
    before the date the new benefit claim is filed". The standards are wages in
    at least two quarters and wages of at least six times the average weekly
    insured wage.

    The model applies the test whether or not the earlier year paid anything. A
    claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The average weekly insured wage is the one that
    nc_ui_monetarily_eligible uses for the month of the claim. The test reads
    neither a weekly benefit amount nor pay from work that is not insured.
    Wages are compared in whole cents, and the amount needed is never rounded
    down. nc_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the North Carolina UI wage test for a later benefit year"
    definition_period = YEAR
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-1.html",
    )
    defined_for = StateCode.NC

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.nc.des.unemployment_insurance.eligibility
        august = parameters(
            period.start.offset(7, MONTH)
        ).gov.states.nc.des.unemployment_insurance.eligibility
        average_weekly_wage = where(
            person("nc_ui_claim_month", period) >= 8,
            august.average_weekly_insured_wage,
            p.average_weekly_insured_wage,
        )
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        quarters = person("nc_ui_quarters_with_wages_since_prior_benefit_year", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Wages must reach the multiple, so a fraction of a cent rounds up. The inner
        # rounding only removes floating-point noise.
        threshold = p.average_weekly_wage_multiplier * average_weekly_wage
        threshold_cents = np.ceil(np.round(threshold * 100, 6)).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (quarters >= p.min_quarters) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
