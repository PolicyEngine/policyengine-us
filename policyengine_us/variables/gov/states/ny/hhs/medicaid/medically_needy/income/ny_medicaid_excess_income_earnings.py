from policyengine_us.model_api import *


class ny_medicaid_excess_income_earnings(Variable):
    value_type = float
    entity = Person
    label = (
        "New York family Medicaid earnings after the temporary Census wage exclusion"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.3",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        # PDF pages 58,62,70,75
        "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58",
    )

    def formula(person, period, parameters):
        # Keep business losses from offsetting a separate wage source.
        census = max_(
            person("ny_medicaid_excess_income_temporary_census_wages", period), 0
        )
        wages = max_(person("employment_income", period) - census, 0)
        pretax = max_(person("pre_tax_health_insurance_premiums", period), 0)
        business = add(
            person,
            period,
            [
                "self_employment_income",
                "sstb_self_employment_income",
                "farm_operations_income",
                "partnership_self_employment_net_earnings",
            ],
        )
        return max_(wages - pretax, 0) + max_(business, 0)
