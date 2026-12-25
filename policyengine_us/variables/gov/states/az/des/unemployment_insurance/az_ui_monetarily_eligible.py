from policyengine_us.model_api import *


class az_ui_monetarily_eligible(Variable):
    documentation = """
    Whether the claimant passes either regular base-period wage test
    (A.R.S. § 23-771(A)(6)) and, with an earlier benefit year, the test of
    wages earned since that year began (az_ui_meets_requalifying_test).
    """

    value_type = bool
    entity = Person
    label = "Arizona UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00771.htm",
        "https://www.azleg.gov/ars/23/00622.htm",
        "https://www.azleg.gov/ars/23/00363.htm",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance
        high_quarter_wages = person("az_ui_high_quarter_wages", period)
        base_period_wages = person("az_ui_base_period_wages", period)
        quarters_with_wages = person("az_ui_quarters_with_wages", period)
        weekly_benefit = person("az_ui_weekly_benefit_amount", period)

        minimum_high_quarter = (
            p.eligibility.minimum_wage * p.eligibility.high_quarter_multiplier
        )
        meets_high_quarter_test = (high_quarter_wages >= minimum_high_quarter) & (
            base_period_wages
            >= high_quarter_wages * p.eligibility.base_period_multiplier
        )

        meets_alternate_test = (
            (quarters_with_wages >= p.eligibility.minimum_quarters)
            & (weekly_benefit == p.wba.max_amount)
            & (base_period_wages >= p.eligibility.taxable_wage_limit)
        )
        meets_base_period_test = meets_high_quarter_test | meets_alternate_test
        meets_requalifying_test = person("az_ui_meets_requalifying_test", period)
        return meets_base_period_test & meets_requalifying_test
