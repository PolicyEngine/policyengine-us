from policyengine_us.model_api import *


class nc_ui_monetarily_eligible(Variable):
    documentation = """
    Whether base-period wages and quarters make the claim valid and give a
    weekly benefit of at least $15 (G.S. 96-14.1(b)) and, for a claimant with
    an earlier benefit year, whether wages paid since it began meet the same
    wage and quarter standards again (nc_ui_meets_requalifying_test).
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for North Carolina Unemployment Insurance"
    definition_period = YEAR
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html",
    )
    defined_for = StateCode.NC

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.nc.des.unemployment_insurance
        august = parameters(
            period.start.offset(7, MONTH)
        ).gov.states.nc.des.unemployment_insurance.eligibility
        claim_month = person("nc_ui_claim_month", period)
        average_weekly_wage = where(
            claim_month >= 8,
            august.average_weekly_insured_wage,
            p.eligibility.average_weekly_insured_wage,
        )
        base_period_wages = person("nc_ui_base_period_wages", period)
        quarters_with_wages = person("nc_ui_quarters_with_wages", period)
        last_two_quarters_wages = person("nc_ui_last_two_quarters_wages", period)

        meets_quarters_test = quarters_with_wages >= p.eligibility.min_quarters
        meets_base_period_wages_test = (
            base_period_wages
            >= p.eligibility.average_weekly_wage_multiplier * average_weekly_wage
        )
        # A whole-dollar benefit floor is equivalent to testing wages before
        # division and rounding. The last two quarters need at least $15 × 52.
        meets_weekly_minimum = (
            last_two_quarters_wages >= p.wba.min_amount * p.wba.divisor
        )
        meets_requalifying_test = person("nc_ui_meets_requalifying_test", period)
        return (
            meets_quarters_test
            & meets_base_period_wages_test
            & meets_weekly_minimum
            & meets_requalifying_test
        )
