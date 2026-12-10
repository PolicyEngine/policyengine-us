from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.deed.unemployment_insurance.mn_ui_benefit_account_effective_date import (
    benefit_account_amounts,
)


class mn_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Minnesota Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.07#stat.268.07.2",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.035#stat.268.035.23",
    )

    def formula_2026(person, period, parameters):
        # No DEED source gives the threshold for an account effective before
        # its first dated value, so such an account is not monetarily eligible.
        (minimum_wages,) = benefit_account_amounts(
            person,
            period,
            parameters,
            "eligibility",
            "min_wage_credits",
            missing=np.nan,
        )
        has_threshold = ~np.isnan(minimum_wages)
        prior_benefit_account = person("mn_ui_has_prior_benefit_account", period) > 0
        base_period_wages = person("mn_ui_base_period_wages", period)
        subsequent_wages = person("mn_ui_subsequent_covered_wages", period)
        qualifying_wages = where(
            prior_benefit_account, subsequent_wages, base_period_wages
        )
        meets_threshold = qualifying_wages >= where(has_threshold, minimum_wages, 0)
        return has_threshold & meets_threshold
