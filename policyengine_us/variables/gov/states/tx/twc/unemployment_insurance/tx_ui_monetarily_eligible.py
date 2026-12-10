from policyengine_us.model_api import *


class tx_ui_monetarily_eligible(Variable):
    """Whether the claimant meets Texas's base period and repeat-claim wage tests."""

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Texas Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.021",
        "https://www.twc.texas.gov/files/jobseekers/unemployment-benefits-handbook-twc.pdf#page=11",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tx.twc.unemployment_insurance.eligibility
        quarters_with_wages = person("tx_ui_quarters_with_wages", period)
        base_period_wages = person("tx_ui_base_period_wages", period)
        weekly_benefit = person("tx_ui_weekly_benefit_amount", period)
        has_prior_benefit_year = person("tx_ui_has_prior_benefit_year", period)
        wages_since_prior_benefit_year = person(
            "tx_ui_wages_since_prior_benefit_year", period
        )

        meets_quarters_test = quarters_with_wages >= p.quarters_with_wages
        meets_base_period_wages_test = (
            base_period_wages >= p.wba_multiplier * weekly_benefit
        )
        meets_prior_benefit_year_test = ~has_prior_benefit_year | (
            wages_since_prior_benefit_year
            >= p.prior_benefit_year_wba_multiplier * weekly_benefit
        )
        return (
            meets_quarters_test
            & meets_base_period_wages_test
            & meets_prior_benefit_year_test
        )
