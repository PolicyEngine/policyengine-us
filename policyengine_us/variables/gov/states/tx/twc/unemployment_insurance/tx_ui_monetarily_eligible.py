from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class tx_ui_monetarily_eligible(Variable):
    """Whether the claimant meets Texas's base period and repeat-claim wage tests.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, high-quarter wages and the number of
    quarters with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring. This is an input-consistency check, not
    a statutory test. High-quarter wages left at zero make the claimant
    ineligible. For a claimant with a prior benefit year the check drops the
    conditions that bound base-period wages from below, because Tex. Labor
    Code § 207.004(b) keeps wages that qualified the earlier claim out of
    benefit wage credits but not out of the § 207.002(a) high quarter.
    """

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
        high_quarter_wages = person("tx_ui_high_quarter_wages", period)
        # A 52-week benefit year (§ 201.011) lets the next base period reach
        # back into the last one. § 207.004(b) then drops wages that qualified
        # the earlier claim from benefit wage credits, while the § 207.002(a)
        # high quarter keeps them, so a repeat claimant's credits, and the
        # quarters that hold them, can leave out the high quarter. For that
        # claimant the check drops only the conditions that bound credits
        # from below; every other check, such as at most four credited
        # quarters, still applies.
        wage_record_fits = ui_wage_record_fits(
            base_period_wages,
            high_quarter_wages,
            quarters_with_wages=quarters_with_wages,
            base_period_wages_can_fall_short=has_prior_benefit_year,
        )
        return (
            wage_record_fits
            & meets_quarters_test
            & meets_base_period_wages_test
            & meets_prior_benefit_year_test
        )
