from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)
from policyengine_us.variables.gov.states.mn.deed.unemployment_insurance.mn_ui_benefit_account_effective_date import (
    benefit_account_amounts,
)


class mn_ui_monetarily_eligible(Variable):
    """Check monetary eligibility for a Minnesota benefit account.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages and high-quarter wages must meet the
    necessary conditions listed in the _ui_wage_records module docstring. This
    is an input-consistency check, not a statutory test. High-quarter wages
    left at zero with positive base-period wages make the claimant
    ineligible. A subsequent account whose base period holds no wages at all
    is a real record, since § 268.07, subd. 2(b) qualifies it on subsequent
    covered wages, so it stays eligible with a $0 benefit.
    """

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
        (minimum_wages,) = benefit_account_amounts(
            person, period, parameters, "eligibility", "min_wage_credits"
        )
        prior_benefit_account = person("mn_ui_has_prior_benefit_account", period) > 0
        base_period_wages = person("mn_ui_base_period_wages", period)
        subsequent_wages = person("mn_ui_subsequent_covered_wages", period)
        qualifying_wages = where(
            prior_benefit_account, subsequent_wages, base_period_wages
        )
        high_quarter_wages = person("mn_ui_high_quarter_wages", period)
        wage_record_fits = ui_wage_record_fits(base_period_wages, high_quarter_wages)
        # § 268.07, subd. 2(b): a subsequent account qualifies on subsequent
        # covered wages alone, so its base period can hold no wages at all.
        no_base_period_wages = (base_period_wages == 0) & (high_quarter_wages == 0)
        record_fits = wage_record_fits | (prior_benefit_account & no_base_period_wages)
        return record_fits & (qualifying_wages >= minimum_wages)
